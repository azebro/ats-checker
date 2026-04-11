from __future__ import annotations


class CrosswalkRepository:
    """Placeholder SOC↔ESCO crosswalk store."""

    def map_soc_to_esco(self, soc_code: str) -> list[str]:
        if not soc_code:
            return []
        return [f"esco://stub/{soc_code.lower()}"]
