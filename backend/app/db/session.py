"""Database session factory.

Configured for Neon (serverless Postgres):
- SSL is required; the connection string must include ?sslmode=require.
- pool_pre_ping recycles stale connections after Neon's idle-timeout disconnects.
- Small pool size suits the free-tier connection limit (max 10 concurrent).
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings

is_sqlite = settings.database_url.startswith("sqlite")
if is_sqlite:
    engine = create_engine(
        settings.database_url,
        connect_args={"check_same_thread": False},
    )
else:
    engine = create_engine(
        settings.database_url,
        pool_pre_ping=True,   # detect and recycle connections dropped by Neon
        pool_size=5,
        max_overflow=5,       # keep total <= 10, within Neon free-tier limit
        connect_args={
            # psycopg2 respects sslmode in the URL, but be explicit for safety
            "connect_timeout": 10,
        },
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """FastAPI dependency that yields a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
