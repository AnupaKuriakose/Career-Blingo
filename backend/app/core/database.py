"""Database connection and session management using SQLAlchemy 2.0."""

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Base ORM class. Every SQLAlchemy table model inherits from this class."""


def _build_engine(database_url: str):
    """Create the SQLAlchemy engine (connection pool) for PostgreSQL or SQLite."""
    connect_args = {}
    if database_url.startswith("sqlite"):
        # SQLite normally restricts a connection to one thread; FastAPI handles requests
        # across worker threads, so we disable that restriction for SQLite local dev.
        connect_args["check_same_thread"] = False

    # `pool_pre_ping=True` checks if a pooled DB connection is still alive before using it.
    engine = create_engine(database_url, connect_args=connect_args, future=True, pool_pre_ping=True)

    # SQLite does not enforce foreign key constraints by default; turn them on per connection.
    if database_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _enable_sqlite_fks(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


# Load settings once and initialize the global engine and session factory.
settings = get_settings()
engine = _build_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that provides one database session per HTTP request.

    Using `yield` in a `try/finally` block guarantees the session closes after
    the route finishes—even if an exception is raised.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
