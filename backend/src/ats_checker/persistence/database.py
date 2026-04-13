from __future__ import annotations

import os
import struct
from urllib.parse import quote_plus

from azure.identity import DefaultAzureCredential
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from ats_checker.core.config import Settings

_ACCESS_TOKEN_SCOPE = "https://database.windows.net/.default"
_SQL_COPT_SS_ACCESS_TOKEN = 1256


def _build_azure_sql_odbc_connection_string(settings: Settings) -> str:
    if not settings.sql_server_fqdn:
        raise ValueError("SQL_SERVER_FQDN must be configured for Azure SQL connections")
    if not settings.sql_database_name:
        raise ValueError("SQL_DATABASE_NAME must be configured for Azure SQL connections")

    return (
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server=tcp:{settings.sql_server_fqdn},1433;"
        f"Database={settings.sql_database_name};"
        "Encrypt=yes;"
        "TrustServerCertificate=no;"
        "Connection Timeout=30;"
    )


def build_database_url_from_config(settings: Settings) -> str:
    if settings.sql_server_fqdn:
        odbc_connect = quote_plus(_build_azure_sql_odbc_connection_string(settings))
        return f"mssql+pyodbc:///?odbc_connect={odbc_connect}"

    sqlite_url = os.getenv("SQLITE_URL")
    if sqlite_url:
        return sqlite_url

    raise ValueError("Configure Azure SQL settings or set SQLITE_URL for local persistence")


def _is_in_memory_sqlite(url: str) -> bool:
    lowered = url.lower()
    return lowered.startswith("sqlite") and (":memory:" in lowered or "mode=memory" in lowered)


def create_engine_from_config(settings: Settings) -> Engine:
    database_url = build_database_url_from_config(settings)

    if database_url.startswith("sqlite"):
        connect_args: dict[str, object] = {"check_same_thread": False}
        engine_kwargs: dict[str, object] = {
            "connect_args": connect_args,
            "future": True,
            "pool_pre_ping": True,
        }
        if _is_in_memory_sqlite(database_url):
            engine_kwargs["poolclass"] = StaticPool
        return create_engine(database_url, **engine_kwargs)

    engine = create_engine(database_url, future=True, pool_pre_ping=True)
    credential = DefaultAzureCredential()

    @event.listens_for(engine, "do_connect")
    def _provide_access_token(
        _dialect: object,
        _connection_record: object,
        cargs: list[object],
        cparams: dict[str, object],
    ) -> None:
        if cargs and isinstance(cargs[0], str):
            cargs[0] = cargs[0].replace(";Trusted_Connection=Yes", "")

        raw_token = credential.get_token(_ACCESS_TOKEN_SCOPE).token.encode("utf-16-le")
        token_struct = struct.pack(f"<I{len(raw_token)}s", len(raw_token), raw_token)
        attrs_before: dict[str | int, object] = dict(cparams.get("attrs_before", {}))  # type: ignore[call-overload]
        attrs_before[_SQL_COPT_SS_ACCESS_TOKEN] = token_struct
        cparams["attrs_before"] = attrs_before

    return engine


def create_session_factory_from_config(
    settings: Settings,
    *,
    engine: Engine | None = None,
) -> sessionmaker[Session]:
    active_engine = engine or create_engine_from_config(settings)
    return sessionmaker(bind=active_engine, autoflush=False, expire_on_commit=False)
