from __future__ import annotations


class ESCOIndex:
    """Placeholder ESCO skill index."""

    def search(self, skill_name: str) -> list[str]:
        cleaned = skill_name.strip().lower()
        return [cleaned] if cleaned else []
