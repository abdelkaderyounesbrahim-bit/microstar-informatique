from logging.config import fileConfig
from alembic import context
from sqlalchemy import engine_from_config, pool
from backend.app.core.config import settings
from database.base import Base
from database import models  # noqa: F401

config = context.config
migration_database_url = settings.migration_database_url
if settings.is_production and not migration_database_url:
    raise RuntimeError("Run migrations only through the dedicated migration service using MIGRATION_DATABASE_URL.")
if not migration_database_url:
    migration_database_url = settings.database_url
config.set_main_option("sqlalchemy.url", migration_database_url.replace("%", "%%"))
if config.config_file_name is not None:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata


def run_migrations_offline():
    context.configure(url=migration_database_url, target_metadata=target_metadata, literal_binds=True,
                      dialect_opts={"paramstyle": "named"}, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    connectable = engine_from_config(config.get_section(config.config_ini_section, {}), prefix="sqlalchemy.",
                                     poolclass=pool.NullPool, future=True)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True,
                          render_as_batch=migration_database_url.startswith("sqlite"))
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
