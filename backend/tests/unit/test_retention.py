from __future__ import annotations

import hashlib
import importlib.util
from datetime import timedelta
from pathlib import Path
from threading import Event
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, event, insert, select, update
from sqlalchemy.pool import StaticPool

from ats_checker.core.audit import AuditLogger
from ats_checker.core.data_manager import DataManager
from ats_checker.core.errors import JobNotFoundError
from ats_checker.core.models import JobStatus, utc_now
from ats_checker.persistence.sql_job_manager import SQLJobManager
from ats_checker.persistence.tables import job_artifacts, metadata, validation_jobs
from ats_checker.pipeline.jobs import JobManager

pytestmark = pytest.mark.unit


@pytest.fixture(params=["memory", "sql"])
def manager(request: pytest.FixtureRequest):
    if request.param == "memory":
        yield JobManager()
    else:
        engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        metadata.create_all(engine)
        yield SQLJobManager(engine=engine)
        engine.dispose()


def set_created(manager: JobManager, job_id, created_at) -> None:
    if isinstance(manager, SQLJobManager):
        with manager._engine.begin() as connection:
            connection.execute(
                update(validation_jobs)
                .where(validation_jobs.c.job_id == str(job_id))
                .values(created_at=created_at)
            )
    else:
        manager._jobs[job_id].created_at = created_at


def test_job_access_requires_matching_unexpired_token(manager):
    token = "test-token"
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    job = manager.create_job(access_token_hash=token_hash)
    legacy_job = manager.create_job()

    assert manager.check_job_access(job.job_id, token)
    assert not manager.check_job_access(job.job_id, "wrong-token")
    assert not manager.check_job_access(legacy_job.job_id, token)
    assert "access_token_hash" not in job.model_dump()
    if isinstance(manager, SQLJobManager):
        assert SQLJobManager(engine=manager._engine).check_job_access(job.job_id, token)
        with manager._engine.connect() as connection:
            stored = connection.execute(
                select(validation_jobs.c.access_token_hash).where(
                    validation_jobs.c.job_id == str(job.job_id)
                )
            ).scalar_one()
        assert stored == token_hash

    set_created(manager, job.job_id, utc_now() - timedelta(hours=24))
    assert not manager.check_job_access(job.job_id, token)
    assert manager.delete_job(job.job_id)
    assert not manager.check_job_access(job.job_id, token)


def test_sql_startup_requires_job_token_migration(monkeypatch):
    import importlib

    api = importlib.import_module("ats_checker.api.app")
    engine = create_engine("sqlite://")
    manager = SQLJobManager(engine=engine)
    monkeypatch.setattr(api.settings, "sql_server_fqdn", "example.invalid")
    monkeypatch.setattr(api, "SQLJobManager", lambda: manager)

    with pytest.raises(RuntimeError, match="alembic upgrade head"):
        api._create_job_manager()
    metadata.create_all(engine)
    assert api._create_job_manager() is manager
    engine.dispose()


def test_job_token_migration_upgrades_and_downgrades():
    migration_path = (
        Path(__file__).resolve().parents[2] / "migrations/versions/0002_add_job_access_token.py"
    )
    spec = importlib.util.spec_from_file_location("job_token_migration", migration_path)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE validation_jobs (job_id VARCHAR(36) PRIMARY KEY)")
        connection.exec_driver_sql("INSERT INTO validation_jobs (job_id) VALUES ('old-job')")
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()
            row = connection.exec_driver_sql(
                "SELECT access_token_hash FROM validation_jobs WHERE job_id = 'old-job'"
            ).one()
            assert row[0] is None
            migration.downgrade()
        names = {
            column[1] for column in connection.exec_driver_sql("PRAGMA table_info(validation_jobs)")
        }
        assert "access_token_hash" not in names
    engine.dispose()


def test_expiry_removes_only_due_jobs_and_blocks_late_writes(manager, monkeypatch):
    now = utc_now()
    monkeypatch.setattr("ats_checker.core.data_manager.utc_now", lambda: now)
    audit = AuditLogger()
    data = DataManager(manager, audit)
    old = manager.create_job()
    fresh = manager.create_job()
    audit.log_processing(old.job_id, "system", "processing")
    audit.log_processing(fresh.job_id, "system", "processing")
    set_created(manager, old.job_id, now - timedelta(hours=24))
    set_created(manager, fresh.job_id, now - timedelta(hours=24) + timedelta(seconds=1))
    with pytest.raises(JobNotFoundError):
        audit.log_processing(old.job_id, "system", "past retention deadline")
    with pytest.raises(JobNotFoundError):
        manager.update_status(old.job_id, status=JobStatus.COMPLETED)
    if isinstance(manager, SQLJobManager):
        with manager._engine.begin() as connection:
            connection.execute(
                insert(job_artifacts).values(
                    artifact_id=str(uuid4()),
                    job_id=str(old.job_id),
                    created_at=now,
                    artifact_type="report",
                )
            )

    assert data.purge_expired() == 1
    assert manager.get_job(old.job_id) is None
    assert manager.get_job(fresh.job_id) is not None
    assert audit.get_events(old.job_id) == []
    assert len(audit.get_events(fresh.job_id)) == 1
    with pytest.raises(JobNotFoundError):
        audit.log_processing(old.job_id, "system", "late")
    with pytest.raises((JobNotFoundError, RuntimeError)):
        manager.update_status(old.job_id, status=JobStatus.COMPLETED)
    if isinstance(manager, SQLJobManager):
        with manager._engine.connect() as connection:
            assert connection.execute(select(job_artifacts)).all() == []
    assert data.purge_expired() == 0


def test_manual_delete_blocks_inflight_audit_and_status(manager):
    audit = AuditLogger()
    data = DataManager(manager, audit)
    job = manager.create_job()
    audit.log_processing(job.job_id, "system", "start")
    assert data.delete_user_data(job.job_id)["deleted"] is True
    with pytest.raises(JobNotFoundError):
        audit.log_processing(job.job_id, "system", "late")
    with pytest.raises((JobNotFoundError, RuntimeError)):
        manager.update_status(job.job_id, status=JobStatus.COMPLETED)
    assert audit.get_events(job.job_id) == []


def test_cleanup_failure_is_not_reported_as_success(manager, monkeypatch):
    audit = AuditLogger()
    data = DataManager(manager, audit)
    job = manager.create_job()
    audit.log_processing(job.job_id, "system", "start")
    set_created(manager, job.job_id, utc_now() - timedelta(hours=25))

    def fail(*args):
        raise RuntimeError("storage unavailable")

    monkeypatch.setattr(manager, "delete_expired_job", fail)
    with pytest.raises(RuntimeError, match="storage unavailable"):
        data.purge_expired()
    assert manager.get_job(job.job_id) is not None
    assert len(audit.get_events(job.job_id)) == 1


def test_manual_delete_failure_preserves_audit(manager, monkeypatch):
    audit = AuditLogger()
    data = DataManager(manager, audit)
    job = manager.create_job()
    audit.log_processing(job.job_id, "system", "start")

    def fail(*args):
        raise RuntimeError("storage unavailable")

    monkeypatch.setattr(manager, "delete_job", fail)
    with pytest.raises(RuntimeError, match="storage unavailable"):
        data.delete_user_data(job.job_id)
    assert manager.get_job(job.job_id) is not None
    assert len(audit.get_events(job.job_id)) == 1


def test_cleanup_continues_after_one_job_fails(manager, monkeypatch):
    audit = AuditLogger()
    data = DataManager(manager, audit)
    failed = manager.create_job()
    other = manager.create_job()
    for job in (failed, other):
        audit.log_processing(job.job_id, "system", "start")
        set_created(manager, job.job_id, utc_now() - timedelta(hours=25))
    original_delete = manager.delete_expired_job

    def delete(job_id, cutoff):
        if job_id == failed.job_id:
            raise RuntimeError("storage unavailable")
        return original_delete(job_id, cutoff)

    monkeypatch.setattr(manager, "delete_expired_job", delete)
    with pytest.raises(RuntimeError, match="storage unavailable"):
        data.purge_expired()
    assert manager.get_job(failed.job_id) is not None
    assert len(audit.get_events(failed.job_id)) == 1
    assert manager.get_job(other.job_id) is None
    assert audit.get_events(other.job_id) == []


def test_sql_expiry_rolls_back_artifacts_on_job_delete_failure(monkeypatch):
    engine = create_engine("sqlite://")
    metadata.create_all(engine)
    manager = SQLJobManager(engine=engine)
    data = DataManager(manager, AuditLogger())
    job = manager.create_job()
    now = utc_now()
    set_created(manager, job.job_id, now - timedelta(hours=25))
    with engine.begin() as connection:
        connection.execute(
            insert(job_artifacts).values(
                artifact_id=str(uuid4()), job_id=str(job.job_id), created_at=now
            )
        )

    def fail_job_delete(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("DELETE FROM validation_jobs"):
            raise RuntimeError("delete failed")

    event.listen(engine, "before_cursor_execute", fail_job_delete)
    with pytest.raises(RuntimeError, match="delete failed"):
        data.purge_expired()
    event.remove(engine, "before_cursor_execute", fail_job_delete)
    assert manager.get_job(job.job_id) is not None
    with engine.connect() as connection:
        assert len(connection.execute(select(job_artifacts)).all()) == 1
    assert data.purge_expired() == 1
    engine.dispose()


def test_sql_inflight_update_cannot_reinsert_deleted_job(monkeypatch):
    engine = create_engine("sqlite://")
    metadata.create_all(engine)
    manager = SQLJobManager(engine=engine)
    job = manager.create_job()
    original_load = manager._load_row

    def load_then_delete(job_id):
        row = original_load(job_id)
        assert manager.delete_job(job_id)
        return row

    monkeypatch.setattr(manager, "_load_row", load_then_delete)
    with pytest.raises(RuntimeError, match="Concurrent modification"):
        manager.update_status(job.job_id, status=JobStatus.COMPLETED)
    monkeypatch.setattr(manager, "_load_row", original_load)
    assert manager.get_job(job.job_id) is None
    engine.dispose()


def test_remote_deletion_is_reconciled(manager):
    audit = AuditLogger()
    data = DataManager(manager, audit)
    job = manager.create_job()
    audit.log_processing(job.job_id, "system", "start")
    assert manager.delete_job(job.job_id)
    assert data.purge_expired() == 0
    assert audit.get_events(job.job_id) == []


def test_job_delete_endpoint_removes_local_audit():
    from fastapi.testclient import TestClient

    from ats_checker.api.app import _new_job_token, app, audit_logger, job_manager

    token, token_hash = _new_job_token()
    job = job_manager.create_job(access_token_hash=token_hash)
    audit_logger.log_processing(job.job_id, "system", "start")
    response = TestClient(app).delete(
        f"/api/v1/jobs/{job.job_id}", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 204
    assert audit_logger.get_events(job.job_id) == []
    with pytest.raises(JobNotFoundError):
        audit_logger.log_processing(job.job_id, "system", "late")


def test_job_delete_endpoint_reports_storage_failure(monkeypatch):
    from fastapi.testclient import TestClient

    from ats_checker.api.app import _new_job_token, app, audit_logger, job_manager

    token, token_hash = _new_job_token()
    job = job_manager.create_job(access_token_hash=token_hash)
    audit_logger.log_processing(job.job_id, "system", "start")
    original_delete = job_manager.delete_job

    def fail(*args):
        raise RuntimeError("storage unavailable")

    monkeypatch.setattr(job_manager, "delete_job", fail)
    response = TestClient(app, raise_server_exceptions=False).delete(
        f"/api/v1/jobs/{job.job_id}", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 500
    assert len(audit_logger.get_events(job.job_id)) == 1
    monkeypatch.setattr(job_manager, "delete_job", original_delete)
    assert original_delete(job.job_id)
    audit_logger.clear_events_for_job(job.job_id)


def test_lifespan_runs_cleanup_and_stops(monkeypatch):
    from fastapi.testclient import TestClient

    from ats_checker.api.app import app, data_manager

    cleaned = Event()
    monkeypatch.setattr(data_manager, "purge_expired", lambda: cleaned.set())
    with TestClient(app):
        assert cleaned.wait(5)
