from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timedelta
from pathlib import Path
from threading import RLock
from uuid import UUID, uuid4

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

_TERMINAL_STATUSES = {
    JobStatus.COMPLETED,
    JobStatus.FAILED,
    JobStatus.EXPIRED,
    JobStatus.DELETED,
    JobStatus.DEAD_LETTERED,
}
JOB_RETENTION = timedelta(hours=24)


def _access_token_matches(token: str, expected_hash: str) -> bool:
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    return hmac.compare_digest(expected_hash, token_hash)


class JobManager:
    """In-memory MVP job registry used by the FastAPI application."""

    def __init__(self) -> None:
        self._jobs: dict[UUID, ValidationJob] = {}
        self._artifacts: dict[UUID, list[str]] = {}
        self._access_tokens: dict[UUID, str] = {}
        self._lock = RLock()

    @staticmethod
    def _normalise_job_id(job_id: UUID | str) -> UUID | None:
        if isinstance(job_id, UUID):
            return job_id
        try:
            return UUID(str(job_id))
        except (TypeError, ValueError, AttributeError):
            return None

    @staticmethod
    def _normalise_stage(stage: JobStage | str | None) -> JobStage | None:
        if stage is None or isinstance(stage, JobStage):
            return stage
        try:
            return JobStage(stage)
        except ValueError:
            return None

    @staticmethod
    def _normalise_error(error: JobError | str | None) -> JobError | None:
        if error is None or isinstance(error, JobError):
            return error
        return JobError(code="JobFailed", message=error)

    def _require_job(self, job_id: UUID | str) -> ValidationJob:
        normalized_id = self._normalise_job_id(job_id)
        if normalized_id is None:
            raise JobNotFoundError(f"Job {job_id} was not found")

        job = self._jobs.get(normalized_id)
        if job is None:
            raise JobNotFoundError(f"Job {job_id} was not found")
        return job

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

        with self._lock:
            existing = self._jobs.get(job_id)
            if existing is not None:
                return existing.model_copy(deep=True)

            job = ValidationJob(
                job_id=job_id,
                status=JobStatus.QUEUED,
                blob_uri=blob_uri or f"memory://jobs/{job_id}/upload.bin",
                market_profile=market_profile or MarketProfile.uk_default(),
                created_at=utc_now(),
                updated_at=utc_now(),
            )
            self._jobs[job_id] = job
            self._artifacts[job_id] = []
            if access_token_hash is not None:
                self._access_tokens[job_id] = access_token_hash
            return job.model_copy(deep=True)

    def check_job_access(self, job_id: UUID | str, token: str) -> bool:
        normalized_id = self._normalise_job_id(job_id)
        if normalized_id is None:
            return False
        with self._lock:
            job = self._jobs.get(normalized_id)
            expected = self._access_tokens.get(normalized_id)
            return (
                job is not None
                and job.created_at + JOB_RETENTION > utc_now()
                and expected is not None
                and _access_token_matches(token, expected)
            )

    def get_job(self, job_id: UUID | str) -> ValidationJob | None:
        with self._lock:
            normalized_id = self._normalise_job_id(job_id)
            if normalized_id is None:
                return None
            job = self._jobs.get(normalized_id)
            return job.model_copy(deep=True) if job is not None else None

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
        with self._lock:
            normalized_id = self._normalise_job_id(job_id)
            if normalized_id is None:
                raise JobNotFoundError(f"Job {job_id} was not found")

            job = self._require_job(normalized_id).model_copy(deep=True)
            if job.created_at + JOB_RETENTION <= utc_now():
                raise JobNotFoundError(f"Job {job_id} has expired")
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
            self._jobs[normalized_id] = job
            return job.model_copy(deep=True)

    def delete_job(self, job_id: UUID | str) -> bool:
        with self._lock:
            normalized_id = self._normalise_job_id(job_id)
            if normalized_id is None or normalized_id not in self._jobs:
                return False
            self._jobs.pop(normalized_id, None)
            self._artifacts.pop(normalized_id, None)
            self._access_tokens.pop(normalized_id, None)
            return True

    def expired_job_ids(self, cutoff: datetime) -> list[UUID]:
        with self._lock:
            return [job.job_id for job in self._jobs.values() if job.created_at <= cutoff]

    def delete_expired_job(self, job_id: UUID, cutoff: datetime) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.created_at > cutoff:
                return False
            return self.delete_job(job_id)

    def list_jobs(self) -> list[ValidationJob]:
        with self._lock:
            jobs = sorted(self._jobs.values(), key=lambda job: job.created_at, reverse=True)
            return [job.model_copy(deep=True) for job in jobs]
