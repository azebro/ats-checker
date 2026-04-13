from __future__ import annotations

from ats_checker.core.models import CandidateRecord, MatchResult, ParsedJD
from ats_checker.matchers.combined_matcher import CombinedMatcher
from ats_checker.matchers.fuzzy_matcher import FuzzyMatcher
from ats_checker.matchers.jd_parser import BasicJDParser
from ats_checker.matchers.keyword_matcher import KeywordMatcher
from ats_checker.matchers.semantic_matcher import SemanticMatcher
from ats_checker.taxonomy import ESCOIndex, SkillNormalizer


class JDMatchingStage:
    """Stage 4 — parse a JD and run the combined JD matching pipeline."""

    def __init__(
        self,
        *,
        esco_index: ESCOIndex | None = None,
        skill_normalizer: SkillNormalizer | None = None,
    ) -> None:
        self.esco_index = esco_index or ESCOIndex()
        self.skill_normalizer = skill_normalizer or SkillNormalizer(self.esco_index)
        self.parser = BasicJDParser()
        self.matcher = self._build_matcher(self.esco_index)

    @staticmethod
    def _build_matcher(esco_index: ESCOIndex) -> CombinedMatcher:
        keyword_matcher = KeywordMatcher()
        fuzzy_matcher = FuzzyMatcher(esco_index=esco_index)
        semantic_matcher = SemanticMatcher()
        return CombinedMatcher(
            keyword_matcher=keyword_matcher,
            fuzzy_matcher=fuzzy_matcher,
            semantic_matcher=semantic_matcher,
        )


    def process(self, candidate: CandidateRecord, jd_text: str | None) -> MatchResult | None:
        if jd_text is None or not jd_text.strip():
            return None
        parsed_jd = self._normalize_parsed_jd(self.parser.parse(jd_text))
        return self.matcher.match(candidate, parsed_jd)

    def run(
        self, candidate: CandidateRecord, jd_input: ParsedJD | str | None
    ) -> MatchResult | None:
        if jd_input is None:
            return None
        if isinstance(jd_input, ParsedJD):
            return self.matcher.match(candidate, self._normalize_parsed_jd(jd_input))
        return self.process(candidate, jd_input)

    def _normalize_parsed_jd(self, parsed_jd: ParsedJD) -> ParsedJD:
        return parsed_jd.model_copy(
            update={
                "required": parsed_jd.required.model_copy(
                    update={
                        "skills": self._normalize_skill_names(parsed_jd.required.skills),
                    }
                ),
                "preferred": parsed_jd.preferred.model_copy(
                    update={
                        "skills": self._normalize_skill_names(parsed_jd.preferred.skills),
                        "nice_to_have": self._normalize_skill_names(
                            parsed_jd.preferred.nice_to_have
                        ),
                    }
                ),
            }
        )

    def _normalize_skill_names(self, skill_names: list[str]) -> list[str]:
        seen: set[str] = set()
        normalized_skills: list[str] = []
        for skill in self.skill_normalizer.normalize_batch(skill_names):
            normalized_name = skill.canonical_name or skill.name
            if not normalized_name or normalized_name in seen:
                continue
            seen.add(normalized_name)
            normalized_skills.append(normalized_name)
        return normalized_skills
