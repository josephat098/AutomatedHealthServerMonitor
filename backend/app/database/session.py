from typing import AsyncGenerator
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.database.base import Base


def _build_async_engine(database_url: str) -> AsyncEngine:
    if database_url.startswith("sqlite"):
        async_eng = create_async_engine(
            database_url,
            echo=settings.DB_ECHO,
            future=True,
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(async_eng.sync_engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return async_eng

    return create_async_engine(
        database_url,
        echo=settings.DB_ECHO,
        future=True,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_recycle=settings.DB_POOL_RECYCLE,
        pool_pre_ping=settings.DB_POOL_PRE_PING,
    )


def _build_sync_engine(sync_database_url: str) -> Engine:
    if sync_database_url.startswith("sqlite"):
        return create_engine(
            sync_database_url,
            echo=settings.DB_ECHO,
            future=True,
            connect_args={"check_same_thread": False},
        )
    return create_engine(
        sync_database_url,
        echo=settings.DB_ECHO,
        future=True,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_recycle=settings.DB_POOL_RECYCLE,
        pool_pre_ping=settings.DB_POOL_PRE_PING,
    )


engine = _build_async_engine(settings.DATABASE_URL)
sync_engine = _build_sync_engine(settings.SYNC_DATABASE_URL)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

SyncSessionLocal = sessionmaker(
    bind=sync_engine,
    autocommit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency injector that yields an Async SQLAlchemy Session per request
    and guarantees proper closure and transaction rollback on error.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db() -> None:
    """
    Creates tables if they do not exist (used in local SQLite dev and test harnesses).
    In PostgreSQL production environments, Alembic migrations manage schema evolution.
    """
    import app.models  # noqa: F401 - ensure all ORM models are registered on Base.metadata

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
