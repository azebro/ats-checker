from __future__ import annotations

from ats_checker.core.models import CandidateRecord, ExtractionMetadata, LayoutReport
from ats_checker.extractors.base import BaseExtractor
from ats_checker.extractors.contact_extractor import ContactExtractor


class BERTExtractor(BaseExtractor):
    """Offline fallback extraction stub."""

    def __init__(self) -> None:
        self.contact_extractor = ContactExtractor()

    def extract(self, layout_report: LayoutReport) -> CandidateRecord:
        text = layout_report.parse_result.reading_order_text
        return CandidateRecord(
            contact=self.contact_extractor.extract(text),
            extraction_meta=ExtractionMetadata(
                provider_id="bert-fallback",
                model_id="phase-0-bert",
                prompt_hash="phase-0",
                confidence=0.1,
                fallback_used=True,
            ),
        )
