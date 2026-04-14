from __future__ import annotations

import pytest

from ats_checker.core.config import Settings
from ats_checker.persistence.database import (
    _build_azure_sql_odbc_connection_string,
    _is_in_memory_sqlite,
    build_database_url_from_config,
    create_engine_from_config,
    create_session_factory_from_config,
)

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# _build_azure_sql_odbc_connection_string
# ---------------------------------------------------------------------------


def test_build_odbc_string_success() -> None:
    settings = Settings(
        SQL_SERVER_FQDN="server.database.windows.net",
        SQL_DATABASE_NAME="mydb",
    )
    result = _build_azure_sql_odbc_connection_string(settings)
    assert "server.database.windows.net" in result
    assert "mydb" in result
    assert "ODBC Driver 18" in result


def test_build_odbc_string_missing_server() -> None:
    settings = Settings(SQL_SERVER_FQDN=None, SQL_DATABASE_NAME="mydb")
    with pytest.raises(ValueError, match="SQL_SERVER_FQDN"):
        _build_azure_sql_odbc_connection_string(settings)


def test_build_odbc_string_missing_database() -> None:
    settings = Settings(SQL_SERVER_FQDN="server.database.windows.net", SQL_DATABASE_NAME=None)
    with pytest.raises(ValueError, match="SQL_DATABASE_NAME"):
        _build_azure_sql_odbc_connection_string(settings)


# ---------------------------------------------------------------------------
# build_database_url_from_config
# ---------------------------------------------------------------------------


def test_database_url_azure_sql() -> None:
    settings = Settings(
        SQL_SERVER_FQDN="server.database.windows.net",
        SQL_DATABASE_NAME="mydb",
    )
    url = build_database_url_from_config(settings)
    assert url.startswith("mssql+pyodbc://")


def test_database_url_sqlite_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SQLITE_URL", "sqlite:///test.db")
    settings = Settings(SQL_SERVER_FQDN=None)
    url = build_database_url_from_config(settings)
    assert url == "sqlite:///test.db"


def test_database_url_missing_all_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SQLITE_URL", raising=False)
    settings = Settings(SQL_SERVER_FQDN=None)
    with pytest.raises(ValueError, match="Configure Azure SQL"):
        build_database_url_from_config(settings)


# ---------------------------------------------------------------------------
# _is_in_memory_sqlite
# ---------------------------------------------------------------------------


def test_is_in_memory_sqlite_memory() -> None:
    assert _is_in_memory_sqlite("sqlite:///:memory:") is True


def test_is_in_memory_sqlite_mode_memory() -> None:
    assert _is_in_memory_sqlite("sqlite:///file?mode=memory&cache=shared") is True


def test_is_in_memory_sqlite_file() -> None:
    assert _is_in_memory_sqlite("sqlite:///test.db") is False


def test_is_in_memory_non_sqlite() -> None:
    assert _is_in_memory_sqlite("mssql+pyodbc://something") is False


# ---------------------------------------------------------------------------
# create_engine_from_config — SQLite paths
# ---------------------------------------------------------------------------


def test_create_engine_sqlite_file(monkeypatch: pytest.MonkeyPatch, tmp_path: object) -> None:
    monkeypatch.setenv("SQLITE_URL", "sqlite:///test.db")
    settings = Settings(SQL_SERVER_FQDN=None)
    engine = create_engine_from_config(settings)
    assert engine is not None
    engine.dispose()


def test_create_engine_sqlite_memory(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SQLITE_URL", "sqlite:///:memory:")
    settings = Settings(SQL_SERVER_FQDN=None)
    engine = create_engine_from_config(settings)
    assert engine is not None
    engine.dispose()


# ---------------------------------------------------------------------------
# create_session_factory_from_config
# ---------------------------------------------------------------------------


def test_session_factory_from_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SQLITE_URL", "sqlite:///:memory:")
    settings = Settings(SQL_SERVER_FQDN=None)
    factory = create_session_factory_from_config(settings)
    session = factory()
    assert session is not None
    session.close()


def test_session_factory_with_existing_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SQLITE_URL", "sqlite:///:memory:")
    settings = Settings(SQL_SERVER_FQDN=None)
    engine = create_engine_from_config(settings)
    factory = create_session_factory_from_config(settings, engine=engine)
    session = factory()
    assert session is not None
    session.close()
    engine.dispose()
