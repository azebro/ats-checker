from __future__ import annotations

import logging
import re
from datetime import date

from ats_checker.core.errors import ProviderError
from ats_checker.core.models import (
    CandidateRecord,
    ContactInfo,
    ExperienceSummary,
    ExtractionMetadata,
    LayoutReport,
    Skill,
    UKFields,
    WorkEntry,
)
from ats_checker.core.privacy import redact_for_llm
from ats_checker.extractors.contact_extractor import ContactExtractor
from ats_checker.extractors.date_extractor import DateExtractor
from ats_checker.extractors.education_extractor import EducationExtractor
from ats_checker.llm.azure_foundry import AzureFoundryExtractor

_SKILL_SPLIT_RE = re.compile(r"[,;/|•]\s*")
_RIGHT_TO_WORK_RE = re.compile(r"(?im)\b(?:right to work|visa status)\s*[:\-]?\s*([^\n]+)")
_NOTICE_PERIOD_RE = re.compile(r"(?im)\bnotice period\s*[:\-]?\s*([^\n]+)")
_DRIVING_RE = re.compile(r"(?im)\bdriving licen[cs]e\s*[:\-]?\s*([^\n]+)")
_CLEARANCE_RE = re.compile(r"(?im)\b(SC|DV|CTC|BPSS)\b(?:\s+clearance)?")

logger = logging.getLogger(__name__)


class EntityExtractor:
    """Stage 3 entity extraction pipeline with Azure-first and deterministic fallback paths."""

    def __init__(self, llm_extractor: AzureFoundryExtractor | None = None) -> None:
        self.contact_extractor = ContactExtractor()
        self.date_extractor = DateExtractor()
        self.education_extractor = EducationExtractor()
        self.llm_extractor = llm_extractor or AzureFoundryExtractor()

    def process(self, layout_report: LayoutReport) -> CandidateRecord:
        full_text = self._get_full_text(layout_report)
        redacted_text = redact_for_llm(full_text)
        # Contact extraction uses UN-REDACTED text — it runs locally (never
        # sent to LLM), and redaction strips the very data it needs to find.
        contact_window = self._get_contact_window(layout_report, full_text)
        experience_text = self._get_section_text(layout_report, {"experience"}) or redacted_text
        education_text = self._get_section_text(layout_report, {"education", "certifications"})

        contact = self.contact_extractor.extract(contact_window)
        date_ranges = self.date_extractor.extract_date_ranges(experience_text)
        experience = [
            WorkEntry(
                start=range_.start,
                end=range_.end,
                duration_months=self._range_months(range_.start, range_.end),
                description=range_.source_text,
            )
            for range_ in date_ranges
        ]

        deterministic_record = CandidateRecord(
            contact=contact,
            summary=self._extract_summary(layout_report, redacted_text),
            experience=experience,
            education=self.education_extractor.extract(education_text or redacted_text),
            certifications=self.education_extractor.extract_certifications(
                education_text or redacted_text
            ),
            skills=self._extract_skills(layout_report, redacted_text),
            total_experience=self.date_extractor.calculate_experience(date_ranges),
            uk_fields=self._extract_uk_fields(redacted_text),
            extraction_meta=ExtractionMetadata(
                provider_id="stage3-fallback",
                model_id="deterministic-extractors",
                prompt_hash="deterministic-stage3",
                confidence=0.6,
                fallback_used=True,
            ),
        )

        try:
            llm_result = self.llm_extractor.extract(redacted_text, CandidateRecord)
        except ProviderError as exc:
            logger.error(
                "LLM extraction FAILED — using deterministic fallback only. "
                "Endpoint=%s Deployment=%s Error: %s",
                getattr(self.llm_extractor, "endpoint", "N/A"),
                getattr(self.llm_extractor, "deployment", "N/A"),
                exc,
            )
            return deterministic_record

        if llm_result.validated_output is None:
            logger.warning("LLM returned no structured output — using deterministic fallback")
            return deterministic_record

        logger.info(
            "LLM extraction succeeded: model=%s tokens=%d cost=$%.4f confidence=%.2f",
            llm_result.model_id,
            llm_result.token_usage,
            llm_result.cost_usd,
            llm_result.confidence,
        )
        merged = self._merge_records(deterministic_record, llm_result.validated_output)
        merged.extraction_meta = ExtractionMetadata(
            provider_id=llm_result.provider_id,
            model_id=llm_result.model_id,
            prompt_hash=llm_result.prompt_hash or "azure-foundry",
            confidence=llm_result.confidence,
            fallback_used=llm_result.fallback_used,
            token_usage=llm_result.token_usage,
            cost_usd=llm_result.cost_usd,
        )
        return merged

    def _get_full_text(self, layout_report: LayoutReport) -> str:
        section_text = "\n\n".join(
            section.text.strip() for section in layout_report.sections if section.text.strip()
        )
        return (
            section_text
            or layout_report.parse_result.reading_order_text
            or layout_report.parse_result.raw_text
        )

    def _get_contact_window(self, layout_report: LayoutReport, text: str) -> str:
        # Contact details almost always appear in the document header/preamble,
        # ABOVE the first section heading.  Section text starts after headings,
        # so using sections[0].text misses the preamble.  Always prefer the raw
        # parse output which preserves the full document including the header.
        raw = layout_report.parse_result.reading_order_text or layout_report.parse_result.raw_text
        if raw and raw.strip():
            return raw[:500]
        if layout_report.sections:
            first_section_text = layout_report.sections[0].text.strip()
            if first_section_text:
                return first_section_text[:500]
        return text[:500]

    @staticmethod
    def _get_section_text(layout_report: LayoutReport, names: set[str]) -> str:
        chunks = [
            section.text.strip()
            for section in layout_report.sections
            if section.canonical_name in names and section.text.strip()
        ]
        return "\n\n".join(chunks)

    def _extract_summary(self, layout_report: LayoutReport, text: str) -> str:
        summary_text = self._get_section_text(layout_report, {"summary"})
        if summary_text:
            return summary_text[:280]
        paragraphs = [chunk.strip() for chunk in text.split("\n\n") if chunk.strip()]
        return paragraphs[0][:280] if paragraphs else ""

    def _extract_skills(self, layout_report: LayoutReport, text: str) -> list[Skill]:
        section_source = self._get_section_text(layout_report, {"skills"})
        source = section_source or text
        skills: dict[str, Skill] = {}
        for line in source.splitlines():
            lowered = line.lower()
            if section_source:
                candidate_text = line
            elif any(
                keyword in lowered for keyword in ("skill", "technology", "competenc", "tools")
            ):
                _, separator, payload = line.partition(":")
                candidate_text = payload if separator else line
            else:
                candidate_text = line if line.startswith(("•", "-", "*")) else ""
            for token in _SKILL_SPLIT_RE.split(candidate_text):
                cleaned = token.strip(" -*•")
                if len(cleaned) < 2:
                    continue
                if cleaned.lower() in {
                    "skills",
                    "key skills",
                    "technical skills",
                    "core competencies",
                }:
                    continue
                key = cleaned.lower()
                skills.setdefault(key, Skill(name=cleaned, canonical_name=key))
        return list(skills.values())

    def _extract_uk_fields(self, text: str) -> UKFields:
        right_to_work_match = _RIGHT_TO_WORK_RE.search(text)
        notice_match = _NOTICE_PERIOD_RE.search(text)
        driving_match = _DRIVING_RE.search(text)
        clearance_match = _CLEARANCE_RE.search(text)
        return UKFields(
            right_to_work=right_to_work_match.group(1).strip() if right_to_work_match else None,
            notice_period=notice_match.group(1).strip() if notice_match else None,
            driving_licence=driving_match.group(1).strip() if driving_match else None,
            security_clearance=clearance_match.group(1).upper() if clearance_match else None,
        )

    @staticmethod
    def _range_months(start: date | str | None, end: date | str | None) -> int:
        if not isinstance(start, date) or not isinstance(end, date):
            return 0
        return (end.year - start.year) * 12 + (end.month - start.month) + 1

    def _merge_records(
        self,
        fallback: CandidateRecord,
        llm_record: CandidateRecord,
    ) -> CandidateRecord:
        total_experience = llm_record.total_experience
        if total_experience == ExperienceSummary():
            total_experience = fallback.total_experience
        uk_fields = (
            llm_record.uk_fields if llm_record.uk_fields != UKFields() else fallback.uk_fields
        )
        return CandidateRecord(
            contact=ContactInfo(
                name=llm_record.contact.name or fallback.contact.name,
                email=llm_record.contact.email or fallback.contact.email,
                phone=llm_record.contact.phone or fallback.contact.phone,
                location=llm_record.contact.location or fallback.contact.location,
                linkedin=llm_record.contact.linkedin or fallback.contact.linkedin,
                github=llm_record.contact.github or fallback.contact.github,
            ),
            summary=llm_record.summary or fallback.summary,
            experience=llm_record.experience or fallback.experience,
            education=llm_record.education or fallback.education,
            skills=llm_record.skills or fallback.skills,
            certifications=llm_record.certifications or fallback.certifications,
            languages=llm_record.languages or fallback.languages,
            total_experience=total_experience,
            uk_fields=uk_fields,
            extraction_meta=llm_record.extraction_meta,
        )


class EntityExtractionStage:
    """Backward-compatible pipeline stage wrapper for Stage 3 extraction."""

    def __init__(self, extractor: EntityExtractor | None = None) -> None:
        self.extractor = extractor or EntityExtractor()

    def run(self, layout_report: LayoutReport) -> CandidateRecord:
        return self.extractor.process(layout_report)
