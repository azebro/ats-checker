from __future__ import annotations

from ats_checker.core.models import ScoreReport, ScoringInput
from ats_checker.scoring.engine import ScoringEngine


class ScoringStage:
    """Stage 5 — produce the score report from upstream stage outputs."""

    def __init__(self) -> None:
        self.engine = ScoringEngine()

    def process(self, scoring_input: ScoringInput) -> ScoreReport:
        return self.engine.score(scoring_input)

    def run(self, scoring_input: ScoringInput) -> ScoreReport:
        return self.process(scoring_input)
