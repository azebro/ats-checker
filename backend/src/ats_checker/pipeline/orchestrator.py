from __future__ import annotations

from collections.abc import Callable
from time import perf_counter
from typing import TypeVar
from uuid import UUID

from ats_checker.core.errors import ATSCheckerError
from ats_checker.core.models import (
    FileInput,
    JobError,
    JobStage,
    JobStatus,
    MarketContext,
    MarketProfile,
    ScoreReport,
    ScoringInput,
)
from ats_checker.pipeline.jobs import JobManager
from ats_checker.pipeline.stage1_triage import FileTriageStage
from ats_checker.pipeline.stage2_layout import LayoutAnalysisStage
from ats_checker.pipeline.stage3_extraction import EntityExtractionStage
from ats_checker.pipeline.stage4_matching import JDMatchingStage
from ats_checker.pipeline.stage5_scoring import ScoringStage

T = TypeVar("T")


class PipelineOrchestrator:
    """Sequential 5-stage orchestrator for the Phase 1 MVP pipeline."""

    def __init__(self, job_manager: JobManager) -> None:
        self.job_manager = job_manager
        self.stage1 = FileTriageStage()
        self.stage2 = LayoutAnalysisStage()
        self.stage3 = EntityExtractionStage()
        self.stage4 = JDMatchingStage()
        self.stage5 = ScoringStage()

    def run(
        self,
        job_id: UUID | str,
        file_content: bytes,
        filename: str,
        jd_text: str | None = None,
        market_profile: str = "uk",
        *,
        content_type: str | None = None,
    ) -> ScoreReport:
        file_input = FileInput(
            content=file_content,
            filename=filename,
            content_type=content_type or "application/octet-stream",
            market_context=self._build_market_context(market_profile),
        )
        stage_timings: dict[str, int] = {}
        current_stage = JobStage.TRIAGE

        try:
            self.job_manager.update_status(job_id, status=JobStatus.PROCESSING, stage=current_stage)
            parse_result = self._run_stage(
                stage_timings,
                current_stage,
                lambda: self.stage1.run(file_input),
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

            current_stage = JobStage.MATCHING
            self.job_manager.update_status(job_id, status=JobStatus.PROCESSING, stage=current_stage)
            match_result = self._run_stage(
                stage_timings,
                current_stage,
                lambda: self.stage4.process(candidate, jd_text),
            )

            current_stage = JobStage.SCORING
            self.job_manager.update_status(job_id, status=JobStatus.PROCESSING, stage=current_stage)
            score_report = self._run_stage(
                stage_timings,
                current_stage,
                lambda: self.stage5.run(
                    ScoringInput(
                        layout_report=layout_report,
                        candidate=candidate,
                        match_result=match_result,
                        market_context=file_input.market_context,
                    )
                ),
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
            raise ATSCheckerError(
                "Internal error", details={"stage": current_stage.value}
            ) from exc

    @staticmethod
    def _build_market_context(market_profile: str) -> MarketContext:
        profile_id = market_profile.strip().lower() or "uk"
        if profile_id == "uk":
            return MarketContext(profile=MarketProfile.uk_default())
        return MarketContext(
            profile=MarketProfile(profile_id=profile_id, name=profile_id.upper())
        )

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
