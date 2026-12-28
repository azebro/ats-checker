from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from pydantic import TypeAdapter
from sqlalchemy import delete, desc, insert, select, update
from sqlalchemy.engine import Engine

from ats_checker.core.config import get_settings
from ats_checker.core.errors import JobNotFoundError
from ats_checker.core.models import (
    FileInput,
    JobError,
    JobStage,
    JobStatus,
    MarketProfile,
    ScoreReport,
    ValidationJob,
    utc_now,
)
from ats_checker.persistence.database import create_engine_from_config
from ats_checker.persistence.tables import job_artifacts, validation_jobs
from ats_checker.pipeline.jobs import (
    _TERMINAL_STATUSES,
    JOB_RETENTION,
    JobManager,
    _access_token_matches,
)

_STAGE_TIMINGS_ADAPTER = TypeAdapter(dict[str, int])


class SQLJobManager(JobManager):
    """SQL-backed job registry shared across API and worker processes."""

    def __init__(self, *, engine: Engine | None = None) -> None:
        super().__init__()
        self._engine = engine or create_engine_from_config(get_settings())

    @staticmethod
    def _serialize_stage_timings(stage_timings: dict[str, int]) -> str:
        return _STAGE_TIMINGS_ADAPTER.dump_json(stage_timings).decode("utf-8")

    @staticmethod
    def _normalise_datetime(value: object) -> datetime | None:
        if value is None:
            return None
        if isinstance(value, datetime):
            return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        if isinstance(value, str):
            parsed = datetime.fromisoformat(value)
            return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)
        raise TypeError(f"Unsupported datetime value: {value!r}")

    def _job_to_record(self, job: ValidationJob, *, version: int) -> dict[str, Any]:
        return {
            "job_id": str(job.job_id),
            "status": job.status.value,
            "current_stage": job.current_stage.value if job.current_stage is not None else None,
            "blob_uri": job.blob_uri,
            "market_profile": job.market_profile.model_dump_json(),
            "created_at": job.created_at,
            "updated_at": job.updated_at,
            "completed_at": job.completed_at,
            "retry_count": job.retry_count,
            "error": job.error.model_dump_json() if job.error is not None else None,
            "result": job.result.model_dump_json() if job.result is not None else None,
            "pipeline_version": job.pipeline_version,
            "model_id": job.model_id,
            "prompt_hash": job.prompt_hash,
            "taxonomy_version": job.taxonomy_version,
            "stage_timings": self._serialize_stage_timings(job.stage_timings),
            "fallback_used": job.fallback_used,
            "cost_usd": job.cost_usd,
            "version": version,
        }

    def _row_to_job(self, row: dict[str, Any]) -> ValidationJob:
        current_stage = row["current_stage"]
        return ValidationJob(
            job_id=row["job_id"],
            status=JobStatus(row["status"]),
            current_stage=JobStage(current_stage) if current_stage is not None else None,
            blob_uri=row["blob_uri"],
            market_profile=MarketProfile.model_validate_json(row["market_profile"]),
            created_at=self._normalise_datetime(row["created_at"]) or row["created_at"],
            updated_at=self._normalise_datetime(row["updated_at"]) or row["updated_at"],
            completed_at=self._normalise_datetime(row["completed_at"]),
            retry_count=row["retry_count"] or 0,
            error=JobError.model_validate_json(row["error"]) if row["error"] else None,
            result=ScoreReport.model_validate_json(row["result"]) if row["result"] else None,
            pipeline_version=row["pipeline_version"] or "0.1.0",
            model_id=row["model_id"],
            prompt_hash=row["prompt_hash"],
            taxonomy_version=row["taxonomy_version"],
            stage_timings=(
                _STAGE_TIMINGS_ADAPTER.validate_json(row["stage_timings"])
                if row["stage_timings"]
                else {}
            ),
            fallback_used=bool(row["fallback_used"]),
            cost_usd=float(row["cost_usd"] or 0.0),
        )

    def _load_row(self, normalized_id: UUID) -> dict[str, Any] | None:
        with self._engine.connect() as connection:
            row = (
                connection.execute(
                    select(validation_jobs).where(validation_jobs.c.job_id == str(normalized_id))
                )
                .mappings()
                .first()
            )
        return dict(row) if row is not None else None

    def _require_job(self, job_id: UUID | str) -> ValidationJob:
        normalized_id = self._normalise_job_id(job_id)
        if normalized_id is None:
            raise JobNotFoundError(f"Job {job_id} was not found")

        row = self._load_row(normalized_id)
        if row is None:
            raise JobNotFoundError(f"Job {job_id} was not found")
        return self._row_to_job(row)

    def create_job(
        self,
        file_input: FileInput | None = None,
        *,
        blob_uri: str | None = None,
        market_profile: MarketProfile | None = None,
        idempotency_key: UUID | None = None,
        access_token_hash: str | None = None,
    ) -> ValidationJob:
        job_id = idempotency_key or uuid4()
        if file_input is not None:
            filename = Path(file_input.filename).name or "upload.bin"
            blob_uri = f"memory://jobs/{job_id}/{filename}"
            market_profile = file_input.market_context.profile

        with self._engine.begin() as connection:
            existing = (
                connection.execute(
                    select(validation_jobs).where(validation_jobs.c.job_id == str(job_id))
                )
                .mappings()
                .first()
            )
            if existing is not None:
                return self._row_to_job(dict(existing)).model_copy(deep=True)

            now = utc_now()
            job = ValidationJob(
                job_id=job_id,
                status=JobStatus.QUEUED,
                blob_uri=blob_uri or f"memory://jobs/{job_id}/upload.bin",
                market_profile=market_profile or MarketProfile.uk_default(),
                created_at=now,
                updated_at=now,
            )
            record = self._job_to_record(job, version=1)
            record["access_token_hash"] = access_token_hash
            connection.execute(insert(validation_jobs).values(record))
            return job.model_copy(deep=True)

    def check_job_access(self, job_id: UUID | str, token: str) -> bool:
        normalized_id = self._normalise_job_id(job_id)
        if normalized_id is None:
            return False
        with self._engine.connect() as connection:
            row = connection.execute(
                select(validation_jobs.c.access_token_hash)
                .where(validation_jobs.c.job_id == str(normalized_id))
                .where(validation_jobs.c.created_at > utc_now() - JOB_RETENTION)
            ).first()
        if row is None or row[0] is None:
            return False
        return _access_token_matches(token, row[0])

    def get_job(self, job_id: UUID | str) -> ValidationJob | None:
        normalized_id = self._normalise_job_id(job_id)
        if normalized_id is None:
            return None

        row = self._load_row(normalized_id)
        return self._row_to_job(row).model_copy(deep=True) if row is not None else None

    def update_status(
        self,
        job_id: UUID | str,
        status: JobStatus | None = None,
        current_stage: JobStage | str | None = None,
        stage: JobStage | str | None = None,
        market_profile: MarketProfile | None = None,
        error: JobError | str | None = None,
        result: ScoreReport | None = None,
        stage_timings: dict[str, int] | None = None,
        fallback_used: bool | None = None,
        cost_usd: float | None = None,
        model_id: str | None = None,
        prompt_hash: str | None = None,
        taxonomy_version: str | None = None,
    ) -> ValidationJob:
        normalized_id = self._normalise_job_id(job_id)
        if normalized_id is None:
            raise JobNotFoundError(f"Job {job_id} was not found")

        persisted_row = self._load_row(normalized_id)
        if persisted_row is None:
            raise JobNotFoundError(f"Job {job_id} was not found")

        current_version = int(persisted_row["version"] or 1)
        job = self._row_to_job(persisted_row).model_copy(deep=True)
        if job.created_at + JOB_RETENTION <= utc_now():
            raise JobNotFoundError(f"Job {job_id} has expired")

        with self._engine.begin() as connection:
            if status is not None:
                job.status = status

            next_stage = stage if stage is not None else current_stage
            normalized_stage = self._normalise_stage(next_stage)
            if normalized_stage is not None:
                job.current_stage = normalized_stage
            elif status in _TERMINAL_STATUSES:
                job.current_stage = None

            if market_profile is not None:
                job.market_profile = market_profile

            normalized_error = self._normalise_error(error)
            if normalized_error is not None:
                job.error = normalized_error
            elif status not in {JobStatus.FAILED, JobStatus.RETRYING}:
                job.error = None

            if result is not None:
                job.result = result
            if stage_timings is not None:
                job.stage_timings = {**job.stage_timings, **stage_timings}
            if fallback_used is not None:
                job.fallback_used = fallback_used
            if cost_usd is not None:
                job.cost_usd = cost_usd
            if model_id is not None:
                job.model_id = model_id
            if prompt_hash is not None:
                job.prompt_hash = prompt_hash
            if taxonomy_version is not None:
                job.taxonomy_version = taxonomy_version

            job.updated_at = utc_now()
            if status in _TERMINAL_STATUSES:
                job.completed_at = utc_now()
            else:
                job.completed_at = None

            result_proxy = connection.execute(
                update(validation_jobs)
                .where(validation_jobs.c.job_id == str(normalized_id))
                .where(validation_jobs.c.version == current_version)
                .where(validation_jobs.c.created_at > utc_now() - JOB_RETENTION)
                .values(self._job_to_record(job, version=current_version + 1))
            )
            if result_proxy.rowcount != 1:
                raise RuntimeError(f"Concurrent modification detected or job {job_id} expired")

            return job.model_copy(deep=True)

    def delete_job(self, job_id: UUID | str) -> bool:
        normalized_id = self._normalise_job_id(job_id)
        if normalized_id is None:
            return False

        with self._engine.begin() as connection:
            connection.execute(
                delete(job_artifacts).where(job_artifacts.c.job_id == str(normalized_id))
            )
            result_proxy = connection.execute(
                delete(validation_jobs).where(validation_jobs.c.job_id == str(normalized_id))
            )
            return result_proxy.rowcount == 1

    def expired_job_ids(self, cutoff: datetime) -> list[UUID]:
        with self._engine.connect() as connection:
            rows = connection.execute(
                select(validation_jobs.c.job_id).where(validation_jobs.c.created_at <= cutoff)
            )
            return [UUID(row[0]) for row in rows]

    def delete_expired_job(self, job_id: UUID, cutoff: datetime) -> bool:
        with self._engine.begin() as connection:
            row = connection.execute(
                select(validation_jobs.c.job_id)
                .where(validation_jobs.c.job_id == str(job_id))
                .where(validation_jobs.c.created_at <= cutoff)
                .with_for_update()
            ).first()
            if row is None:
                return False
            connection.execute(delete(job_artifacts).where(job_artifacts.c.job_id == str(job_id)))
            result = connection.execute(
                delete(validation_jobs)
                .where(validation_jobs.c.job_id == str(job_id))
                .where(validation_jobs.c.created_at <= cutoff)
            )
            if result.rowcount != 1:
                raise RuntimeError(f"Failed to delete expired job {job_id}")
            return True

    def list_jobs(self) -> list[ValidationJob]:
        with self._engine.connect() as connection:
            rows = (
                connection.execute(
                    select(validation_jobs).order_by(desc(validation_jobs.c.created_at))
                )
                .mappings()
                .all()
            )
        return [self._row_to_job(dict(row)).model_copy(deep=True) for row in rows]
