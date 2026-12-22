"""Vector store abstraction and Neon Postgres + pgvector implementation."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv
from fastembed import TextEmbedding
from pgvector.psycopg import register_vector
from psycopg_pool import ConnectionPool

from app.db.postgres import require_postgres
from app.db.vector_store_base import VectorStoreBase

logger = logging.getLogger(__name__)

# Load .env if present; fail fast at import time if DATABASE_URL (or override) is missing.
_here = Path(__file__).resolve()
for _candidate in (
    _here.parents[3] / ".env",
    _here.parents[2] / ".env",
    Path(".env"),
):
    if _candidate.is_file():
        load_dotenv(_candidate)
        break

def _resolve_database_url() -> str:
    return (
        os.environ.get("VECTOR_DATABASE_URL")
        or os.environ.get("NEON_DATABASE_URL")
        or os.environ.get("DATABASE_URL")
        or ""
    ).strip()


_DB_URL = _resolve_database_url()
if not _DB_URL:
    raise RuntimeError(
        "DATABASE_URL is required (or set NEON_DATABASE_URL / VECTOR_DATABASE_URL to override)"
    )

EMBEDDING_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DEFAULT_EXEMPLARS_PATH = _here.parents[1] / "lang" / "exemplars.json"


class NeonVectorStore(VectorStoreBase):
    """Neon Serverless Postgres + pgvector implementation using PgBouncer (-pooler)."""

    def __init__(self, dsn: Optional[str] = None) -> None:
        conninfo = (dsn or _resolve_database_url()).strip()
        if not conninfo:
            raise RuntimeError(
                "DATABASE_URL is required (or set NEON_DATABASE_URL / VECTOR_DATABASE_URL to override)"
            )
        self._dsn = require_postgres(conninfo)
        # PgBouncer transaction-pooling mode requires disabling prepared statements
        # (psycopg v3 prepare_threshold=None, equivalent to asyncpg statement_cache_size=0).
        self._pool = ConnectionPool(
            conninfo=self._dsn,
            min_size=1,
            max_size=10,
            open=True,
            configure=self._configure_connection,
            kwargs={"prepare_threshold": None, "autocommit": True},
        )

    @staticmethod
    def _configure_connection(conn: Any) -> None:
        register_vector(conn)

    def close(self) -> None:
        self._pool.close()

    def add_exemplar(
        self,
        text: str,
        intent: str,
        language: str,
        embedding: list[float],
    ) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                """
                INSERT INTO exemplars (text, intent, language, embedding)
                VALUES (%s, %s, %s, %s::vector)
                ON CONFLICT (text, intent) DO NOTHING
                """,
                (text, intent, language, embedding),
            )

    def add_exemplars_batch(self, rows: list[tuple[str, str, str, list[float]]]) -> None:
        """Insert a batch of (text, intent, language, embedding) in a single transaction."""
        if not rows:
            return
        with self._pool.connection() as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.executemany(
                        """
                        INSERT INTO exemplars (text, intent, language, embedding)
                        VALUES (%s, %s, %s, %s::vector)
                        ON CONFLICT (text, intent) DO NOTHING
                        """,
                        rows,
                    )

    def search_similar(
        self,
        embedding: list[float],
        k: int = 5,
        language: str | None = None,
    ) -> list[dict]:
        params: dict[str, Any] = {"query_vec": embedding, "k": k}
        where_clause = ""
        if language:
            where_clause = "WHERE language = %(language)s\n"
            params["language"] = language

        sql = (
            "SELECT intent, language, text, embedding <=> %(query_vec)s::vector AS distance\n"
            "FROM exemplars\n"
            f"{where_clause}"
            "ORDER BY distance\n"
            "LIMIT %(k)s;"
        )
        with self._pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                rows = cur.fetchall()

        results: list[dict] = []
        for intent, lang, text, dist in rows:
            distance = float(dist)
            similarity = max(0.0, min(1.0, 1.0 - distance))
            results.append(
                {
                    "intent": intent,
                    "language": lang,
                    "text": text,
                    "distance": distance,
                    "similarity": similarity,
                }
            )
        return results

    def get_exemplar_by_id(self, exemplar_id: int) -> dict | None:
        with self._pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, text, intent, language FROM exemplars WHERE id = %s",
                    (exemplar_id,),
                )
                row = cur.fetchone()
        if not row:
            return None
        return {
            "id": int(row[0]),
            "text": row[1],
            "intent": row[2],
            "language": row[3],
        }

    def count(self) -> int:
        with self._pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM exemplars")
                row = cur.fetchone()
        return int(row[0]) if row else 0


def seed_exemplars(
    force: bool = False,
    store: Optional[VectorStoreBase] = None,
    exemplars_path: Optional[Path] = None,
    embedder: Optional[TextEmbedding] = None,
) -> int:
    """Seed backend/app/lang/exemplars.json into Neon pgvector in batches of 50."""
    target_store = store or NeonVectorStore()
    if target_store.count() > 0 and not force:
        logger.info("exemplars already seeded")
        return 0

    path = exemplars_path or DEFAULT_EXEMPLARS_PATH
    with open(path, "r", encoding="utf-8") as f:
        items = json.load(f)

    if not items:
        return 0

    model = embedder or TextEmbedding(model_name=EMBEDDING_MODEL_NAME)
    texts = [item["text"] for item in items]
    vectors = [list(map(float, vec)) for vec in model.embed(texts)]

    batch_size = 50
    inserted = 0
    for start in range(0, len(items), batch_size):
        chunk_items = items[start : start + batch_size]
        chunk_vecs = vectors[start : start + batch_size]
        if isinstance(target_store, NeonVectorStore):
            batch_rows = [
                (it["text"], it["intent"], it["language"], vec)
                for it, vec in zip(chunk_items, chunk_vecs)
            ]
            target_store.add_exemplars_batch(batch_rows)
        else:
            for it, vec in zip(chunk_items, chunk_vecs):
                target_store.add_exemplar(it["text"], it["intent"], it["language"], vec)
        inserted += len(chunk_items)

    logger.info("Seeded %d exemplars into vector store", inserted)
    return inserted
