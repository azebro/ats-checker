from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from ats_checker.core.audit import AuditLogger
from ats_checker.core.errors import JobNotFoundError
from ats_checker.pipeline.jobs import JobManager

_DEFAULT_RETENTION_HOURS = 24


class DataManager:
    """Handle GDPR data subject requests: export, deletion, retention info."""

    def __init__(
        self, job_manager: JobManager, audit_logger: AuditLogger
    ) -> None:
        self._job_manager = job_manager
        self._audit_logger = audit_logger

    def export_user_data(self, job_id: UUID) -> dict:
        """Export all data associated with a job for GDPR data portability.

        Returns structured dict with job metadata, processing results,
        and audit trail. Does NOT include raw CV/JD content.
        """
        job = self._job_manager.get_job(job_id)
        if job is None:
            raise JobNotFoundError(f"Job {job_id} was not found")

        self._audit_logger.log_data_export(
            job_id, "user", "GDPR data portability export"
        )

        audit_events = self._audit_logger.get_events(job_id)

        return {
            "job_id": str(job.job_id),
            "metadata": {
                "status": job.status.value,
                "created_at": job.created_at.isoformat(),
                "updated_at": job.updated_at.isoformat(),
                "completed_at": (
                    job.completed_at.isoformat() if job.completed_at else None
                ),
                "market_profile": job.market_profile.profile_id,
                "pipeline_version": job.pipeline_version,
            },
            "processing": {
                "stage_timings": job.stage_timings,
                "model_id": job.model_id,
                "fallback_used": job.fallback_used,
            },
            "result": (
                job.result.model_dump(mode="json") if job.result else None
            ),
            "audit_trail": [
                {
                    "event_id": str(e.event_id),
                    "event_type": e.event_type,
                    "timestamp": e.timestamp.isoformat(),
                    "details": e.details,
                }
                for e in audit_events
            ],
        }

    def delete_user_data(self, job_id: UUID) -> dict:
        """Delete all data for GDPR right to erasure. Returns confirmation."""
        job = self._job_manager.get_job(job_id)
        if job is None:
            raise JobNotFoundError(f"Job {job_id} was not found")

        audit_count = self._audit_logger.clear_events_for_job(job_id)
        deleted = self._job_manager.delete_job(job_id)

        self._audit_logger.log_data_deletion(
            job_id, "user", "GDPR right to erasure — all data deleted"
        )

        return {
            "job_id": str(job_id),
            "deleted": deleted,
            "items_removed": {
                "job_record": deleted,
                "audit_events": audit_count,
            },
        }

    def get_retention_info(self, job_id: UUID) -> dict:
        """Return retention schedule info for a job."""
        job = self._job_manager.get_job(job_id)
        if job is None:
            raise JobNotFoundError(f"Job {job_id} was not found")

        expires_at = job.created_at + timedelta(hours=_DEFAULT_RETENTION_HOURS)

        data_types = ["job_metadata", "processing_results", "audit_events"]
        if job.result is not None:
            data_types.append("score_report")

        return {
            "job_id": str(job.job_id),
            "created_at": job.created_at.isoformat(),
            "expires_at": expires_at.isoformat(),
            "retention_hours": _DEFAULT_RETENTION_HOURS,
            "status": job.status.value,
            "data_types_held": data_types,
        }
