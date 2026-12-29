from __future__ import annotations

from logging.config import fileConfig
from typing import Any

import sqlalchemy as sa
from alembic import context
from alembic.ddl.mssql import MSSQLImpl
from sqlalchemy import pool

from ats_checker.core.config import get_settings
from ats_checker.persistence.database import (
    build_database_url_from_config,
    create_engine_from_config,
)
from ats_checker.persistence.tables import metadata

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = metadata


class MSSQLLongRevisionImpl(MSSQLImpl):
    """Keep SQL Server's version column wide enough for existing revision IDs."""

    __dialect__ = "mssql"

    def version_table_impl(
        self,
        *,
        version_table: str,
        version_table_schema: str | None,
        version_table_pk: bool,
        **kw: Any,
    ) -> sa.Table:
        table = super().version_table_impl(
            version_table=version_table,
            version_table_schema=version_table_schema,
            version_table_pk=version_table_pk,
            **kw,
        )
        table.c.version_num.type = sa.String(64)
        return table


def _resolve_database_url() -> str:
    try:
        return build_database_url_from_config(get_settings())
    except ValueError:
        return config.get_main_option("sqlalchemy.url")


def run_migrations_offline() -> None:
    url = _resolve_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    settings = get_settings()
    try:
        connectable = create_engine_from_config(settings)
    except ValueError:
        configuration = config.get_section(config.config_ini_section, {})
        configuration["sqlalchemy.url"] = _resolve_database_url()
        from sqlalchemy import engine_from_config

        connectable = engine_from_config(
            configuration,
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
