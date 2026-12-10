"""SQLAlchemy engine, session factory, and database bootstrap."""

from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from health_voice_backend.core.config import Settings
from health_voice_backend.db.models import Base
from health_voice_backend.db.repositories import PostgresUserRepository


def build_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy 2.0 engine (PostgreSQL in production, SQLite supported in tests)."""
    if database_url.startswith("sqlite"):
        kwargs: dict[str, object] = {"connect_args": {"check_same_thread": False}}
        if ":memory:" in database_url:
            kwargs["poolclass"] = StaticPool
        return create_engine(database_url, **kwargs)
    return create_engine(database_url, pool_pre_ping=True)


@lru_cache(maxsize=4)
def get_engine(database_url: str) -> Engine:
    """Return a cached SQLAlchemy Engine for the configured DATABASE_URL."""
    return build_engine(database_url)


@lru_cache(maxsize=4)
def get_session_factory(database_url: str) -> sessionmaker[Session]:
    """Return a cached SQLAlchemy session factory."""
    engine = get_engine(database_url)
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_database(settings: Settings) -> None:
    """Create tables if missing and idempotently seed default clinic accounts."""
    engine = get_engine(settings.database_url)
    Base.metadata.create_all(bind=engine)
    session_factory = get_session_factory(settings.database_url)
    PostgresUserRepository(session_factory).seed_default_users(settings)
