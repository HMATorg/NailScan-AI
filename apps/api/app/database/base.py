from __future__ import annotations

from collections.abc import AsyncGenerator
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


def _build_engine():
    settings = get_settings()
    url = settings.database_url
    if url.startswith("sqlite"):
        # Ensure parent directory exists for SQLite file
        if ":///" in url:
            rel_path = url.split(":///", 1)[1]
            if rel_path and rel_path != ":memory:":
                p = Path(rel_path)
                if not p.is_absolute():
                    p = Path(__file__).resolve().parents[2] / p
                p.parent.mkdir(parents=True, exist_ok=True)
                url = f"sqlite+aiosqlite:///{p.as_posix()}"
        return create_async_engine(url, echo=False, future=True)
    return create_async_engine(
        url,
        echo=False,
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
        future=True,
    )


engine = _build_engine()
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db() -> None:
    # Ensure all models are imported before create_all
    import app.database.models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
