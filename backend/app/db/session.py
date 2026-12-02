from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

_db_url = get_settings().database_url
_connect_args = (
    {"statement_cache_size": 0}
    if _db_url.startswith("postgresql+asyncpg://") and ":5432" in _db_url
    else {}
)

engine = create_async_engine(
    _db_url,
    pool_pre_ping=True,
    connect_args=_connect_args,
)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
