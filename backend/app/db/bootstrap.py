"""Apply every SQL migration and the Dabba seed data. Safe to run on each start.

Does nothing on SQLite, where only the simulated food-ordering flow is available.
"""

from __future__ import annotations

from pathlib import Path

import psycopg

from app.db.dabba_repo import _get_dsn
from app.db.postgres import PostgresRequired
from app.db.seed_dabba import seed_dabba

MIGRATIONS = Path(__file__).resolve().parent / "migrations"


def bootstrap() -> None:
    try:
        dsn = _get_dsn()
    except PostgresRequired:
        print("No Postgres configured: skipping Postgres setup (offline mode).")
        return
    with psycopg.connect(dsn, autocommit=True, prepare_threshold=None) as conn:
        for path in sorted(MIGRATIONS.glob("*.sql")):
            conn.execute(path.read_text(encoding="utf-8"))
    print(f"Postgres ready: {seed_dabba(dsn)}")


if __name__ == "__main__":
    bootstrap()
