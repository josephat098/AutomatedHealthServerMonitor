from logging.config import fileConfig
import os
from pathlib import Path
import sys

from alembic import context
from sqlalchemy import engine_from_config, pool

# Ensure backend/ is importable regardless of the working directory
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402
from app.models import Base  # noqa: E402 - imports all ORM models onto Base.metadata

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

_PLACEHOLDER_URL = "driver://user:pass@localhost/dbname"


def get_database_url() -> str:
    """
    Resolves the synchronous SQLAlchemy URL for Alembic migrations:
    1. `-x db_url=...` CLI argument
    2. Explicit `sqlalchemy.url` set programmatically (non-placeholder)
    3. Current Settings().SYNC_DATABASE_URL (from env / .env)
    """
    x_args = context.get_x_argument(as_dictionary=True)
    if "db_url" in x_args and x_args["db_url"]:
        return x_args["db_url"]

    configured_url = config.get_main_option("sqlalchemy.url")
    if configured_url and configured_url != _PLACEHOLDER_URL:
        return configured_url

    return Settings().SYNC_DATABASE_URL


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (SQL compilation without live DB connection)."""
    url = get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        render_as_batch=url.startswith("sqlite"),
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode against a live database engine."""
    url = get_database_url()
    section = config.get_section(config.config_ini_section, {}) or {}
    section["sqlalchemy.url"] = url

    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_as_batch=connection.dialect.name == "sqlite",
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
