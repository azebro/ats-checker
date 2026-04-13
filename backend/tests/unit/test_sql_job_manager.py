from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import create_engine, update
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool

from ats_checker.core.models import (
    GapItem,
    JobError,
    JobStage,
    JobStatus,
    MarketProfile,
    Recommendation,
    ScoreReport,
    SeverityLevel,
)
from ats_checker.persistence.sql_job_manager import SQLJobManager
from ats_checker.persistence.tables import metadata, validation_jobs

pytestmark = pytest.mark.unit


@pytest.fixture
def engine() -> Engine:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    metadata.create_all(engine)
    try:
        yield engine
    finally:
        metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def job_manager(engine: Engine) -> SQLJobManager:
    return SQLJobManager(engine=engine)


def test_create_job_creates_and_retrieves_job(job_manager: SQLJobManager) -> None:
    profile = MarketProfile(profile_id="uk-tech", name="UK Tech", validation_rules={"pages": 2})

    created = job_manager.create_job(blob_uri="blob://cv.pdf", market_profile=profile)
    fetched = job_manager.get_job(created.job_id)

    assert fetched is not None
    assert fetched.job_id == created.job_id
    assert fetched.status is JobStatus.QUEUED
    assert fetched.blob_uri == "blob://cv.pdf"
    assert fetched.market_profile == profile
    assert fetched.created_at is not None
    assert fetched.updated_at is not None


def test_create_job_idempotency_returns_existing_job(job_manager: SQLJobManager) -> None:
    job_id = uuid4()

    first = job_manager.create_job(
        blob_uri="blob://same.pdf",
        market_profile=MarketProfile.uk_default(),
        idempotency_key=job_id,
    )
    second = job_manager.create_job(
        blob_uri="blob://different.pdf",
        market_profile=MarketProfile(profile_id="eu", name="Europe"),
        idempotency_key=job_id,
    )

    assert second == first
    assert second.blob_uri == "blob://same.pdf"


def test_update_status_updates_specific_fields(job_manager: SQLJobManager) -> None:
    created = job_manager.create_job(blob_uri="blob://cv.pdf")

    updated = job_manager.update_status(
        created.job_id,
        status=JobStatus.PROCESSING,
        current_stage=JobStage.EXTRACTION,
        stage_timings={"triage_ms": 23},
        fallback_used=True,
        cost_usd=1.25,
        model_id="gpt-4.1",
        prompt_hash="abc123",
        taxonomy_version="esco-1",
    )

    assert updated.status is JobStatus.PROCESSING
    assert updated.current_stage is JobStage.EXTRACTION
    assert updated.stage_timings == {"triage_ms": 23}
    assert updated.fallback_used is True
    assert updated.cost_usd == pytest.approx(1.25)
    assert updated.model_id == "gpt-4.1"
    assert updated.prompt_hash == "abc123"
    assert updated.taxonomy_version == "esco-1"
    assert updated.blob_uri == "blob://cv.pdf"


def test_update_status_terminal_state_sets_completed_and_clears_stage(
    job_manager: SQLJobManager,
) -> None:
    created = job_manager.create_job(blob_uri="blob://cv.pdf")
    job_manager.update_status(created.job_id, current_stage=JobStage.MATCHING)

    completed = job_manager.update_status(
        created.job_id,
        status=JobStatus.COMPLETED,
        result=ScoreReport(total_score=88),
    )

    assert completed.status is JobStatus.COMPLETED
    assert completed.current_stage is None
    assert completed.completed_at is not None
    assert completed.result is not None
    assert completed.result.total_score == 88


def test_update_status_optimistic_locking_raises_on_conflict(
    job_manager: SQLJobManager,
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created = job_manager.create_job(blob_uri="blob://cv.pdf")
    original_load_row = job_manager._load_row

    def stale_load_row(job_id: object) -> dict[str, object] | None:
        row = original_load_row(job_id)
        assert row is not None
        with engine.begin() as connection:
            connection.execute(
                update(validation_jobs)
                .where(validation_jobs.c.job_id == str(created.job_id))
                .values(version=row["version"] + 1)
            )
        return row

    monkeypatch.setattr(job_manager, "_load_row", stale_load_row)

    with pytest.raises(RuntimeError, match="Concurrent modification detected"):
        job_manager.update_status(created.job_id, status=JobStatus.PROCESSING)


def test_delete_job_removes_job(job_manager: SQLJobManager) -> None:
    created = job_manager.create_job(blob_uri="blob://cv.pdf")

    assert job_manager.delete_job(created.job_id) is True
    assert job_manager.get_job(created.job_id) is None
    assert job_manager.delete_job(created.job_id) is False


def test_list_jobs_returns_all_jobs_sorted_desc(job_manager: SQLJobManager) -> None:
    first = job_manager.create_job(blob_uri="blob://first.pdf")
    second = job_manager.create_job(blob_uri="blob://second.pdf")

    jobs = job_manager.list_jobs()

    assert [job.job_id for job in jobs] == [second.job_id, first.job_id]


def test_json_roundtrip_preserves_complex_models(job_manager: SQLJobManager) -> None:
    profile = MarketProfile(
        profile_id="eu-nl",
        name="Netherlands",
        languages=["en", "nl"],
        validation_rules={"photo": "optional", "cefr": True},
        heading_synonyms={"summary": ["personal statement", "profile"]},
    )
    report = ScoreReport(
        total_score=91,
        recommendations=[
            Recommendation(
                category="skills",
                severity=SeverityLevel.WARNING,
                message="Add Azure SQL keywords",
                fix_suggestion="Mention production Azure SQL work explicitly.",
            )
        ],
        gap_analysis=[
            GapItem(
                category="required",
                skill="Azure SQL",
                gap_type="missing_required",
                suggestion="Add Azure SQL examples.",
                match_confidence=0.85,
            )
        ],
        score_comparison={"baseline": 78, "target": 90},
    )

    created = job_manager.create_job(blob_uri="blob://cv.pdf", market_profile=profile)
    job_manager.update_status(
        created.job_id,
        status=JobStatus.FAILED,
        error=JobError(
            code="pipeline_error",
            message="Validation failed",
            details={"stage": "scoring", "retryable": False},
        ),
        result=report,
        stage_timings={"triage_ms": 10, "scoring_ms": 22},
    )

    fetched = job_manager.get_job(created.job_id)

    assert fetched is not None
    assert fetched.market_profile == profile
    assert fetched.result == report
    assert fetched.error is not None
    assert fetched.error.code == "pipeline_error"
    assert fetched.stage_timings == {"triage_ms": 10, "scoring_ms": 22}


def test_get_job_returns_none_for_missing_id(job_manager: SQLJobManager) -> None:
    assert job_manager.get_job(uuid4()) is None
