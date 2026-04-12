from __future__ import annotations

from ats_checker.core.models import CandidateRecord, MatchResult, ParsedJD
from ats_checker.matchers.combined_matcher import CombinedMatcher
from ats_checker.matchers.fuzzy_matcher import FuzzyMatcher
from ats_checker.matchers.jd_parser import BasicJDParser
from ats_checker.matchers.keyword_matcher import KeywordMatcher
from ats_checker.matchers.semantic_matcher import SemanticMatcher


class JDMatchingStage:
    """Stage 4 — parse a JD and run the combined JD matching pipeline."""

    def __init__(self) -> None:
        self.parser = BasicJDParser()
        self.matcher = self._build_matcher()

    @staticmethod
    def _build_matcher() -> CombinedMatcher:
        keyword_matcher = KeywordMatcher()
        fuzzy_matcher = FuzzyMatcher()
        semantic_matcher = SemanticMatcher()
        return CombinedMatcher(
            keyword_matcher=keyword_matcher,
            fuzzy_matcher=fuzzy_matcher,
            semantic_matcher=semantic_matcher,
        )


    def process(self, candidate: CandidateRecord, jd_text: str | None) -> MatchResult | None:
        if jd_text is None or not jd_text.strip():
            return None
        parsed_jd = self.parser.parse(jd_text)
        return self.matcher.match(candidate, parsed_jd)

    def run(
        self, candidate: CandidateRecord, jd_input: ParsedJD | str | None
    ) -> MatchResult | None:
        if jd_input is None:
            return None
        if isinstance(jd_input, ParsedJD):
            return self.matcher.match(candidate, jd_input)
        return self.process(candidate, jd_input)
