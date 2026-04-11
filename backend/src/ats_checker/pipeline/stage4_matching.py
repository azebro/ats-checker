from __future__ import annotations

from ats_checker.core.models import CandidateRecord, MatchResult, ParsedJD
from ats_checker.matchers.jd_parser import BasicJDParser
from ats_checker.matchers.keyword_matcher import KeywordMatcher


class JDMatchingStage:
    """Stage 4 — parse a JD and run deterministic keyword matching."""

    def __init__(self) -> None:
        self.parser = BasicJDParser()
        self.matcher = KeywordMatcher()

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
