"""
SQLAlchemy database engine, session factory, and Base class.
All models must inherit from Base defined here.
"""
from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings

logger = logging.getLogger(__name__)


def _make_engine():
    url = settings.database_url
    # Ensure SQLite data directory exists
    if url.startswith("sqlite"):
        db_path_str = url.replace("sqlite:///", "")
        db_path = Path(db_path_str)
        db_path.parent.mkdir(parents=True, exist_ok=True)

    connect_args = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False

    engine = create_engine(
        url,
        connect_args=connect_args,
        echo=False,
    )

    # Enable WAL mode for better concurrent read performance on SQLite
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def set_wal(dbapi_conn, _):
            dbapi_conn.execute("PRAGMA journal_mode=WAL")
            dbapi_conn.execute("PRAGMA foreign_keys=ON")

    logger.info("Database engine created: %s", url.split("?")[0])
    return engine


engine = _make_engine()

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI dependency: yields a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables if they do not already exist."""
    # Import models so they register with Base
    from app.models import business, run, evidence, source  # noqa: F401

    Base.metadata.create_all(bind=engine)
    logger.info("Database tables initialized.")
