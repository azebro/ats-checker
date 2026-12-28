from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect

pytestmark = pytest.mark.unit
BACKEND = Path(__file__).resolve().parents[2]


def _alembic(url: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.update(SQLITE_URL=url, SQL_SERVER_FQDN="", SQL_DATABASE_NAME="")
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND,
        env=env,
        check=True,
        text=True,
        capture_output=True,
    )


def test_sql_server_offline_migration_fits_existing_revision() -> None:
    sql = _alembic("mssql+pyodbc://user:pass@localhost/test", "upgrade", "head", "--sql").stdout
    assert "version_num VARCHAR(64) NOT NULL" in sql
    assert "0001_create_validation_job_tables" in sql
    assert "0002_add_job_access_token" in sql


def test_sqlite_migration_upgrade_and_downgrade(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'migration.db'}"
    _alembic(url, "upgrade", "head")
    engine = create_engine(url)
    assert "access_token_hash" in {
        c["name"] for c in inspect(engine).get_columns("validation_jobs")
    }
    _alembic(url, "downgrade", "0001_create_validation_job_tables")
    assert "access_token_hash" not in {
        c["name"] for c in inspect(engine).get_columns("validation_jobs")
    }
    _alembic(url, "upgrade", "head")
    assert "access_token_hash" in {
        c["name"] for c in inspect(engine).get_columns("validation_jobs")
    }
    engine.dispose()
