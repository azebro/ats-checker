from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from threading import RLock
from uuid import UUID

from ats_checker.core.errors import JobNotFoundError
from ats_checker.core.models import AuditEvent
from ats_checker.core.privacy import RedactionReport


class AuditLogger:
    """Structured audit logging for GDPR compliance tracking."""

    def __init__(self) -> None:
        self._events: list[AuditEvent] = []
        self._lock = RLock()
        self._job_exists: Callable[[UUID], bool] | None = None

    def set_job_exists(self, check: Callable[[UUID], bool]) -> None:
        with self._lock:
            self._job_exists = check

    @contextmanager
    def synchronized(self) -> Iterator[None]:
        with self._lock:
            yield

    def _log(self, event_type: str, job_id: UUID, actor: str, details: str) -> AuditEvent:
        event = AuditEvent(
            job_id=job_id,
            event_type=event_type,
            actor=actor,
            details=details,
        )
        with self._lock:
            if self._job_exists is not None and not self._job_exists(job_id):
                raise JobNotFoundError(f"Job {job_id} was not found or has expired")
            self._events.append(event)
        return event

    def log_data_access(self, job_id: UUID, actor: str, details: str) -> AuditEvent:
        return self._log("data_access", job_id, actor, details)

    def log_data_deletion(self, job_id: UUID, actor: str, details: str) -> AuditEvent:
        return self._log("data_deletion", job_id, actor, details)

    def log_data_export(self, job_id: UUID, actor: str, details: str) -> AuditEvent:
        return self._log("data_export", job_id, actor, details)

    def log_processing(self, job_id: UUID, actor: str, details: str) -> AuditEvent:
        return self._log("processing", job_id, actor, details)

    def log_redaction(self, job_id: UUID, report: RedactionReport) -> AuditEvent:
        details = (
            f"redacted {report.total_redactions} items: "
            + ", ".join(f"{k}={v}" for k, v in sorted(report.redaction_types.items()))
            if report.redaction_types
            else "no redactions applied"
        )
        return self._log("redaction", job_id, "system", details)

    def get_events(self, job_id: UUID | None = None) -> list[AuditEvent]:
        with self._lock:
            if job_id is None:
                return list(self._events)
            return [e for e in self._events if e.job_id == job_id]

    def get_events_by_type(self, event_type: str) -> list[AuditEvent]:
        with self._lock:
            return [e for e in self._events if e.event_type == event_type]

    def clear_events_for_job(self, job_id: UUID) -> int:
        """Remove all audit events for a job. Returns count of removed events."""
        with self._lock:
            before = len(self._events)
            self._events = [e for e in self._events if e.job_id != job_id]
            return before - len(self._events)
