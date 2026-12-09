"""Database engine and sessions (SQLAlchemy 2.0).

The same code runs on Postgres (deployments, local development) and SQLite (tests): only
portable SQL features are used.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    """Base class of every table."""


def make_engine(database_url: str) -> Engine:
    """An engine for ``database_url``, with the settings each database needs."""
    if database_url.startswith("sqlite"):
        if database_url in ("sqlite://", "sqlite:///:memory:"):
            # One shared in-memory database for every thread (used by the tests).
            return create_engine(
                database_url, connect_args={"check_same_thread": False}, poolclass=StaticPool
            )
        Path(database_url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
        return create_engine(database_url, connect_args={"check_same_thread": False})
    # pool_pre_ping replaces connections the database has closed (e.g. after an RDS restart).
    return create_engine(database_url, pool_pre_ping=True)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


# Any fixed number identifies the lock that serialises table creation (7374: the course number).
_CREATE_TABLES_LOCK = 7374


def create_tables(engine: Engine) -> None:
    """Create any missing tables. Safe when several worker processes start at the same time."""
    from . import models  # noqa: F401  (registers the tables on Base.metadata)

    with engine.begin() as connection:
        if connection.dialect.name == "postgresql":
            # The API runs several workers. On an empty database they would all try to create
            # the same tables at once; this lock lets one create them while the others wait.
            connection.execute(
                text("SELECT pg_advisory_xact_lock(:key)"), {"key": _CREATE_TABLES_LOCK}
            )
        Base.metadata.create_all(connection)


def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    """One session per request: committed on success, rolled back on error, always closed."""
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
