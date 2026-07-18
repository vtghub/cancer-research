"""SQLAlchemy engine/session setup.

Two engines share one DATABASE_URL: an async one for the FastAPI app (via
SQLAlchemy's psycopg dialect, which supports both sync and async), and a sync one
for the Celery worker (workers are simpler as plain sync code; no event loop to
manage inside a task).
"""

from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from cancer_research.api.config import settings


class Base(DeclarativeBase):
    pass


async_engine = create_async_engine(settings.database_url, future=True)
AsyncSessionLocal = async_sessionmaker(async_engine, expire_on_commit=False)

# SQLAlchemy's psycopg (v3) dialect supports both sync and async against the same
# URL -- create_engine() here gives the Celery worker a plain sync session with no
# event loop to manage inside a task.
sync_engine = create_engine(settings.database_url, future=True)
SessionLocal = sessionmaker(sync_engine, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        yield session


def get_sync_db() -> Session:
    return SessionLocal()
