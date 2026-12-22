"""Guard for features that only work on Postgres."""

from __future__ import annotations


class PostgresRequired(RuntimeError):
    """Raised at once, instead of letting a psycopg pool retry a SQLite URL."""


def require_postgres(url: str) -> str:
    if not url or url.startswith("sqlite"):
        raise PostgresRequired("This feature needs a Postgres DATABASE_URL")
    return url
