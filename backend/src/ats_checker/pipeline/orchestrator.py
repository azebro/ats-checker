from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from time import perf_counter
from typing import TypeVar
from uuid import UUID

from ats_checker.core.audit import AuditLogger
from ats_checker.core.config import Settings, get_settings
from ats_checker.core.errors import ATSCheckerError
from ats_checker.core.language_detector import LanguageDetector
from ats_checker.core.market_profiles import MarketProfileRegistry
from ats_checker.core.models import (
    CandidateRecord,
    FileInput,
    JobError,
    JobStage,
    JobStatus,
    MarketContext,
    ParseResult,
    ScoreReport,
    ScoringInput,
)
from ats_checker.core.privacy import redact_for_llm_with_report
from ats_checker.parsers.europass_detector import EuropassDetector
from ats_checker.pipeline.jobs import JobManager
from ats_checker.pipeline.stage1_triage import FileTriageStage
from ats_checker.pipeline.stage2_layout import LayoutAnalysisStage
from ats_checker.pipeline.stage3_extraction import EntityExtractionStage
from ats_checker.pipeline.stage4_matching import JDMatchingStage
from ats_checker.pipeline.stage5_scoring import ScoringStage
from ats_checker.scoring.ats_profiles import ATSProfileRegistry
from ats_checker.scoring.ats_simulator import ATSSimulationReport, ATSSimulator
from ats_checker.scoring.engine import ScoringEngine
from ats_checker.taxonomy import (
    CrosswalkRepository,
    ESCOIndex,
    SkillNormalizer,
    TaxonomyLoader,
    UKSOCIndex,
)

T = TypeVar("T")
logger = logging.getLogger(__name__)


class PipelineOrchestrator:
    """Sequential 5-stage orchestrator for the Phase 1 MVP pipeline."""

    def __init__(
        self,
        job_manager: JobManager,
        *,
        audit_logger: AuditLogger | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.job_manager = job_manager
        self.audit_logger = audit_logger
        self.settings = settings or get_settings()
        self.esco_index, self.soc_index, self.crosswalk = self._load_taxonomies()
        self.skill_normalizer = SkillNormalizer(self.esco_index)
        self.stage1 = FileTriageStage()
        self.stage2 = LayoutAnalysisStage()
        self.stage3 = EntityExtractionStage()
        self.stage4 = JDMatchingStage(
            esco_index=self.esco_index,
            skill_normalizer=self.skill_normalizer,
            crosswalk=self.crosswalk,
        )
        self.stage5 = ScoringStage()
        self.language_detector = LanguageDetector()
        self.europass_detector = EuropassDetector()

    def _load_taxonomies(
        self,
    ) -> tuple[ESCOIndex, UKSOCIndex, CrosswalkRepository]:
        data_dir = self.settings.taxonomy_data_dir
        if data_dir is None:
            return ESCOIndex(), UKSOCIndex(), CrosswalkRepository()

        loader = TaxonomyLoader()
        try:
            return loader.load_all(Path(data_dir))
        except Exception:
            logger.exception("Failed to load external taxonomy data from %s", data_dir)
            raise

    def simulate(
        self,
        job_id: UUID | str,
        file_content: bytes,
        filename: str,
        jd_text: str | None = None,
        market_profile: str = "uk",
        vendor_ids: list[str] | None = None,
        *,
        market_profile_explicit: bool = True,
        content_type: str | None = None,
    ) -> ATSSimulationReport:
        file_input = FileInput(
            content=file_content,
            filename=filename,
            content_type=content_type or "application/octet-stream",
            market_context=self._build_market_context(market_profile),
        )
        stage_timings: dict[str, int] = {}
        current_stage = JobStage.TRIAGE

        try:
            self.job_manager.update_status(
                job_id,
                status=JobStatus.PROCESSING,
                stage=current_stage,
            )
            parse_result = self._run_stage(
                stage_timings,
                current_stage,
                lambda: self.stage1.run(file_input),
            )
            self._enrich_market_context(
                parse_result,
                file_input.market_context,
                explicit_selection=market_profile_explicit,
                jd_text=jd_text,
            )

            current_stage = JobStage.LAYOUT
            self.job_manager.update_status(job_id, status=JobStatus.PROCESSING, stage=current_stage)
            layout_report = self._run_stage(
                stage_timings,
                current_stage,
                lambda: self.stage2.run(parse_result),
            )

            current_stage = JobStage.EXTRACTION
            self.job_manager.update_status(job_id, status=JobStatus.PROCESSING, stage=current_stage)
            candidate = self._run_stage(
                stage_timings,
                current_stage,
                lambda: self.stage3.run(layout_report),
            )
            candidate = self._normalize_skills(candidate)
            candidate = self._classify_occupations(candidate)

            current_stage = JobStage.MATCHING
            self.job_manager.update_status(
                job_id,
                status=JobStatus.PROCESSING,
                stage=current_stage,
            )
            match_result = self._run_stage(
                stage_timings,
                current_stage,
                lambda: self.stage4.process(candidate, jd_text),
            )

            scoring_input = ScoringInput(
                layout_report=layout_report,
                candidate=candidate,
                match_result=match_result,
                market_context=file_input.market_context,
            )

            simulator = ATSSimulator(ScoringEngine(), ATSProfileRegistry())
            report = simulator.simulate(scoring_input, vendor_ids=vendor_ids)

            self.job_manager.update_status(
                job_id,
                status=JobStatus.COMPLETED,
                stage_timings=stage_timings,
                fallback_used=candidate.extraction_meta.fallback_used,
                cost_usd=candidate.extraction_meta.cost_usd,
                model_id=candidate.extraction_meta.model_id,
                prompt_hash=candidate.extraction_meta.prompt_hash,
                taxonomy_version="phase-1-mvp",
                market_profile=file_input.market_context.profile,
            )
            return report

        except ATSCheckerError as exc:
            self.job_manager.update_status(
                job_id,
                status=JobStatus.FAILED,
                error=JobError(
                    code=exc.__class__.__name__, message=exc.message, details=exc.details
                ),
                stage_timings=stage_timings,
                stage=current_stage,
            )
            raise
        except Exception as exc:  # pragma: no cover
            self.job_manager.update_status(
                job_id,
                status=JobStatus.FAILED,
                error=JobError(
                    code="InternalError",
                    message="Internal error",
                    details={"stage": current_stage.value, "unhandled": True},
                ),
                stage_timings=stage_timings,
                stage=current_stage,
            )
            raise ATSCheckerError("Internal error", details={"stage": current_stage.value}) from exc

    def run(
        self,
        job_id: UUID | str,
        file_content: bytes,
        filename: str,
        jd_text: str | None = None,
        market_profile: str = "uk",
        *,
        market_profile_explicit: bool = True,
        content_type: str | None = None,
    ) -> ScoreReport:
        file_input = FileInput(
            content=file_content,
            filename=filename,
            content_type=content_type or "application/octet-stream",
            market_context=self._build_market_context(market_profile),
        )
        uid = job_id if isinstance(job_id, UUID) else UUID(str(job_id))
        stage_timings: dict[str, int] = {}
        current_stage = JobStage.TRIAGE

        try:
            if self.audit_logger is not None:
                self.audit_logger.log_data_access(uid, "system", f"CV data received: {filename}")

            self.job_manager.update_status(
                job_id,
                status=JobStatus.PROCESSING,
                stage=current_stage,
            )
            parse_result = self._run_stage(
                stage_timings,
                current_stage,
                lambda: self.stage1.run(file_input),
            )
            self._enrich_market_context(
                parse_result,
                file_input.market_context,
                explicit_selection=market_profile_explicit,
                jd_text=jd_text,
            )
            self.job_manager.update_status(
                job_id,
                status=JobStatus.PROCESSING,
                stage=current_stage,
                stage_timings=stage_timings,
                market_profile=file_input.market_context.profile,
            )

            current_stage = JobStage.LAYOUT
            self.job_manager.update_status(
                job_id,
                status=JobStatus.PROCESSING,
                stage=current_stage,
            )
            layout_report = self._run_stage(
                stage_timings,
                current_stage,
                lambda: self.stage2.run(parse_result),
            )

            current_stage = JobStage.EXTRACTION
            self.job_manager.update_status(
                job_id,
                status=JobStatus.PROCESSING,
                stage=current_stage,
            )
            candidate = self._run_stage(
                stage_timings,
                current_stage,
                lambda: self.stage3.run(layout_report),
            )
            candidate = self._normalize_skills(candidate)
            candidate = self._classify_occupations(candidate)

            if self.audit_logger is not None:
                text = (
                    layout_report.parse_result.reading_order_text
                    or layout_report.parse_result.raw_text
                )
                report = redact_for_llm_with_report(text)
                self.audit_logger.log_redaction(uid, report)
                self.audit_logger.log_processing(
                    uid,
                    "system",
                    f"LLM extraction: provider={candidate.extraction_meta.provider_id}"
                    f" model={candidate.extraction_meta.model_id}",
                )

            current_stage = JobStage.MATCHING
            self.job_manager.update_status(
                job_id,
                status=JobStatus.PROCESSING,
                stage=current_stage,
            )
            match_result = self._run_stage(
                stage_timings,
                current_stage,
                lambda: self.stage4.process(candidate, jd_text),
            )

            current_stage = JobStage.SCORING
            self.job_manager.update_status(job_id, status=JobStatus.PROCESSING, stage=current_stage)
            scoring_input = ScoringInput(
                layout_report=layout_report,
                candidate=candidate,
                match_result=match_result,
                market_context=file_input.market_context,
            )

            score_report = self._run_stage(
                stage_timings,
                current_stage,
                lambda: self.stage5.run(scoring_input),
            )

            self.job_manager.update_status(
                job_id,
                status=JobStatus.COMPLETED,
                result=score_report,
                stage_timings=stage_timings,
                fallback_used=candidate.extraction_meta.fallback_used,
                cost_usd=candidate.extraction_meta.cost_usd,
                model_id=candidate.extraction_meta.model_id,
                prompt_hash=candidate.extraction_meta.prompt_hash,
                taxonomy_version="phase-1-mvp",
                market_profile=file_input.market_context.profile,
            )

            if self.audit_logger is not None:
                self.audit_logger.log_data_access(
                    uid,
                    "system",
                    f"Results returned: score={score_report.total_score}",
                )

            return score_report
        except ATSCheckerError as exc:
            self.job_manager.update_status(
                job_id,
                status=JobStatus.FAILED,
                error=JobError(
                    code=exc.__class__.__name__, message=exc.message, details=exc.details
                ),
                stage_timings=stage_timings,
                stage=current_stage,
            )
            raise
        except Exception as exc:  # pragma: no cover - defensive catch for API stability
            self.job_manager.update_status(
                job_id,
                status=JobStatus.FAILED,
                error=JobError(
                    code="InternalError",
                    message="Internal error",
                    details={"stage": current_stage.value, "unhandled": True},
                ),
                stage_timings=stage_timings,
                stage=current_stage,
            )
            raise ATSCheckerError("Internal error", details={"stage": current_stage.value}) from exc

    @staticmethod
    def _build_market_context(market_profile: str) -> MarketContext:
        profile_id = market_profile.strip().lower() or "uk"
        return MarketContext(profile=MarketProfileRegistry.get(profile_id))

    def _enrich_market_context(
        self,
        parse_result: ParseResult,
        market_context: MarketContext,
        *,
        explicit_selection: bool,
        jd_text: str | None,
    ) -> None:
        text = parse_result.reading_order_text or parse_result.raw_text
        cv_language, _ = self.language_detector.detect_with_confidence(text)
        market_context.cv_language = cv_language

        if jd_text:
            jd_language, _ = self.language_detector.detect_with_confidence(jd_text)
            market_context.jd_language = jd_language

        metadata = parse_result.metadata
        europass_detected = self.europass_detector.is_europass(text, metadata)
        market_context.europass_detected = europass_detected

        if europass_detected:
            market_context.profile = MarketProfileRegistry.get("europass")
        elif not explicit_selection and cv_language is not None:
            profile = MarketProfileRegistry.get_by_language(cv_language)
            if profile is not None:
                market_context.profile = profile

        metadata["cv_language"] = market_context.cv_language
        metadata["jd_language"] = market_context.jd_language
        metadata["europass_detected"] = market_context.europass_detected
        metadata["market_profile"] = market_context.profile.profile_id
        metadata["heading_synonyms"] = market_context.profile.heading_synonyms

    def _run_stage(
        self,
        stage_timings: dict[str, int],
        stage: JobStage,
        operation: Callable[[], T],
    ) -> T:
        start = perf_counter()
        try:
            return operation()
        finally:
            stage_timings[stage.value] = max(1, int((perf_counter() - start) * 1000))

    def _normalize_skills(self, candidate: CandidateRecord) -> CandidateRecord:
        if not candidate.skills:
            return candidate

        normalized = self.skill_normalizer.normalize_batch(
            [skill.name for skill in candidate.skills]
        )
        candidate.skills = [
            normalized_skill.model_copy(update={"proficiency": original.proficiency})
            for original, normalized_skill in zip(candidate.skills, normalized, strict=False)
        ]
        return candidate

    def _classify_occupations(self, candidate: CandidateRecord) -> CandidateRecord:
        """Classify job titles in work entries to UK SOC 2020 codes."""
        if not candidate.experience:
            return candidate

        for entry in candidate.experience:
            if not entry.title or entry.soc_code is not None:
                continue
            matches = self.soc_index.search(entry.title, limit=1)
            if matches:
                entry.soc_code = matches[0].code
                entry.soc_title = matches[0].title
        return candidate
