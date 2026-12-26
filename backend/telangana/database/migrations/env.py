import os
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
platform_dir = os.path.join(backend_dir, "maharera")
for path in (backend_dir, platform_dir):
    if path not in sys.path:
        sys.path.insert(0, path)

from app.core.config import settings
from shared.database.session import Base
import telangana.models.models  # Register Telangana tables in the shared metadata.

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=settings.DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        version_table="alembic_version_telangana",
        include_name=lambda name, type_, parent_names: (
            name.startswith("ts_") if type_ == "table" else True
        ),
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    def run_with_connection(connection) -> None:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            version_table="alembic_version_telangana",
            include_name=lambda name, type_, parent_names: (
                name.startswith("ts_") if type_ == "table" else True
            ),
        )
        with context.begin_transaction():
            context.run_migrations()

    provided_connection = config.attributes.get("connection")
    if provided_connection is not None:
        run_with_connection(provided_connection)
        return

    configuration = config.get_section(config.config_ini_section) or {}
    configuration["sqlalchemy.url"] = settings.DATABASE_URL
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        run_with_connection(connection)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
