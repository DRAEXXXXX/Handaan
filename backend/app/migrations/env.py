from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool

from app.core.config import get_settings
from app.database.base import Base
from app.database.connection import create_db_engine
from app.database.init_db import register_models

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

register_models()
target_metadata = Base.metadata


def get_url() -> str:
    override_url = config.get_main_option("sqlalchemy.url")
    if override_url:
        return override_url
    return get_settings().database_url


def run_migrations_offline() -> None:
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=url.startswith("sqlite"),
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    url = get_url()
    connectable = create_db_engine(url)
    # StaticPool not required here; standard connection check
    _ = pool.NullPool

    with connectable.connect() as connection:
        is_sqlite = url.startswith("sqlite")
        if is_sqlite:
            # SQLite batch migrations recreate referenced tables. Foreign keys
            # must be disabled on the migration connection or DROP TABLE fails
            # when other tables reference the table being rebuilt.
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        try:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                render_as_batch=is_sqlite,
            )

            with context.begin_transaction():
                context.run_migrations()
            # SQLite reports non-transactional DDL; commit explicitly so the
            # version table and migrated schema are not rolled back on close.
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if is_sqlite:
                connection.exec_driver_sql("PRAGMA foreign_keys=ON")
                connection.commit()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
