from __future__ import annotations

import re

from ats_checker.core.models import (
    CandidateRecord,
    ExperienceSummary,
    ExtractionMetadata,
    LayoutReport,
    Skill,
)
from ats_checker.core.privacy import redact_for_llm
from ats_checker.extractors.base import BaseExtractor
from ats_checker.extractors.contact_extractor import ContactExtractor
from ats_checker.extractors.education_extractor import EducationExtractor

_TOKEN_SPLIT_RE = re.compile(r"[,;/|]\s*")


class LLMExtractor(BaseExtractor):
    """Phase 0 stand-in for the cloud structured extractor path."""

    def __init__(self) -> None:
        self.contact_extractor = ContactExtractor()
        self.education_extractor = EducationExtractor()

    def extract(self, layout_report: LayoutReport) -> CandidateRecord:
        text = redact_for_llm(layout_report.parse_result.reading_order_text)
        contact = self.contact_extractor.extract(text)
        education = self.education_extractor.extract(text)
        skills = self._extract_skills(text)
        summary = self._extract_summary(text)
        return CandidateRecord(
            contact=contact,
            summary=summary,
            education=education,
            skills=skills,
            total_experience=ExperienceSummary(years=0, months=0),
            extraction_meta=ExtractionMetadata(
                provider_id="stub-llm",
                model_id="phase-0-placeholder",
                prompt_hash="phase-0",
                confidence=0.25,
            ),
        )

    def _extract_summary(self, text: str) -> str:
        for section in text.split("\n\n"):
            stripped = section.strip()
            if stripped:
                return stripped[:280]
        return ""

    def _extract_skills(self, text: str) -> list[Skill]:
        skills: list[Skill] = []
        for line in text.splitlines():
            lowered = line.lower()
            if "skills" in lowered or "technologies" in lowered:
                _, _, tail = line.partition(":")
                raw_tokens = _TOKEN_SPLIT_RE.split(tail or line)
                for token in raw_tokens:
                    cleaned = token.strip(" -•")
                    if cleaned and cleaned.lower() != "skills":
                        skills.append(Skill(name=cleaned, canonical_name=cleaned.lower()))
        unique: dict[str, Skill] = {skill.name.lower(): skill for skill in skills}
        return list(unique.values())
