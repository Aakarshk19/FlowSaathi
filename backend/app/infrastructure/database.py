from collections.abc import AsyncGenerator
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings

settings = get_settings()
engine = create_async_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


class Base(DeclarativeBase):
    pass


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session


def sync_database_url(url: str) -> str:
    """Convert the async app URL to the sync psycopg URL used by Alembic / bootstrap.

    Hosted Postgres (Neon, Supabase) usually needs TLS: asyncpg spells it ``ssl=require`` while
    psycopg spells it ``sslmode=require``, so the query string is translated as well.
    """
    parts = urlsplit(url.replace("+asyncpg", "+psycopg"))
    query = [("sslmode" if k == "ssl" else k, v) for k, v in parse_qsl(parts.query)]
    query = [(k, v) for k, v in query if k != "prepared_statement_cache_size"]
    return urlunsplit(parts._replace(query=urlencode(query)))
