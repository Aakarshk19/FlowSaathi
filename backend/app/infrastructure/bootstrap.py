"""Database bootstrap: create the database if missing, then apply Alembic migrations."""

import asyncio
import logging

from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url

from app.config import BACKEND_DIR, Settings
from app.infrastructure.database import sync_database_url

logger = logging.getLogger("flowsaathi.bootstrap")


def ensure_database_exists(settings: Settings) -> None:
    url = make_url(sync_database_url(settings.database_url))
    if not url.drivername.startswith("postgresql"):
        return
    import psycopg
    from psycopg import sql

    target = url.database
    admin = url.set(database="postgres").render_as_string(hide_password=False)
    admin = admin.replace("postgresql+psycopg://", "postgresql://")
    try:
        with psycopg.connect(admin, autocommit=True, connect_timeout=10) as connection:
            exists = connection.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", (target,)
            ).fetchone()
            if not exists:
                connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(target)))
                logger.info("Created database %s", target)
    except Exception as exc:  # hosted providers don't allow this; the DB already exists there
        logger.warning("Could not verify/create database %r automatically: %s", target, exc)


def run_migrations() -> None:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(config, "head")


def bootstrap_database_sync(settings: Settings) -> None:
    if settings.auto_create_database:
        ensure_database_exists(settings)
    if settings.auto_migrate:
        run_migrations()


async def bootstrap_database(settings: Settings) -> None:
    await asyncio.to_thread(bootstrap_database_sync, settings)
