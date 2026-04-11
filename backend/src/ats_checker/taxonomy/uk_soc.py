from __future__ import annotations


class UKSOCIndex:
    """Placeholder UK SOC occupation lookup."""

    def lookup(self, job_title: str) -> str | None:
        normalized = job_title.strip().lower()
        if not normalized:
            return None
        return f"SOC-STUB-{abs(hash(normalized)) % 10000:04d}"
