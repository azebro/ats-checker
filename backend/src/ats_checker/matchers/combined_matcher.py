from __future__ import annotations

from ats_checker.core.models import CandidateRecord, MatchResult, ParsedJD, SkillMatch
from ats_checker.matchers.base import BaseMatcher
from ats_checker.matchers.fuzzy_matcher import FuzzyMatcher
from ats_checker.matchers.keyword_matcher import KeywordMatcher
from ats_checker.matchers.semantic_matcher import SemanticMatcher


class CombinedMatcher(BaseMatcher):
    """Run exact, fuzzy/synonym, and semantic matching in priority order."""

    REQUIRED_WEIGHTS: dict[str, float] = {
        "exact": 3.0,
        "synonym": 2.5,
        "fuzzy": 2.5,
        "semantic": 2.0,
    }
    PREFERRED_WEIGHT = 1.5
    EXPERIENCE_FULL_WEIGHT = 2.0
    EXPERIENCE_PARTIAL_WEIGHT = 1.0
    EDUCATION_WEIGHT = 1.5
    PRIORITY: dict[str, int] = {"exact": 4, "synonym": 3, "fuzzy": 2, "semantic": 1}

    def __init__(
        self,
        keyword_matcher: KeywordMatcher,
        fuzzy_matcher: FuzzyMatcher,
        semantic_matcher: SemanticMatcher | None = None,
    ) -> None:
        self.keyword_matcher = keyword_matcher
        self.fuzzy_matcher = fuzzy_matcher
        self.semantic_matcher = semantic_matcher

    def match(self, candidate: CandidateRecord, parsed_jd: ParsedJD) -> MatchResult:
        exact_result = self.keyword_matcher.match(candidate, parsed_jd)
        matches_by_skill = {match.skill: match for match in exact_result.skill_matches}

        fuzzy_result = MatchResult()
        remaining_after_exact = self._build_remaining_jd(parsed_jd, exact_result)
        if remaining_after_exact.required.skills or remaining_after_exact.preferred.skills:
            fuzzy_result = self.fuzzy_matcher.match(candidate, remaining_after_exact)
            self._merge_matches(matches_by_skill, fuzzy_result.skill_matches)

        semantic_result = MatchResult()
        remaining_after_fuzzy = self._build_remaining_jd(
            parsed_jd,
            MatchResult(
                skill_matches=list(matches_by_skill.values()),
                missing_required=fuzzy_result.missing_required,
                missing_preferred=fuzzy_result.missing_preferred,
            ),
        )
        if (
            self.semantic_matcher is not None
            and (remaining_after_fuzzy.required.skills or remaining_after_fuzzy.preferred.skills)
            and self.semantic_matcher.available
        ):
            semantic_result = self.semantic_matcher.match(candidate, remaining_after_fuzzy)
            self._merge_matches(matches_by_skill, semantic_result.skill_matches)

        final_required = [
            skill for skill in parsed_jd.required.skills if skill not in matches_by_skill
        ]
        final_preferred = [
            skill for skill in parsed_jd.preferred.skills if skill not in matches_by_skill
        ]
        ordered_matches = self._ordered_matches(parsed_jd, matches_by_skill)
        overall = self._calculate_overall(
            parsed_jd,
            ordered_matches,
            exact_result.experience_match_score,
            exact_result.education_match_score,
        )

        return MatchResult(
            skill_matches=ordered_matches,
            missing_required=final_required,
            missing_preferred=final_preferred,
            experience_match_score=exact_result.experience_match_score,
            education_match_score=exact_result.education_match_score,
            overall_match_pct=overall,
        )

    def _build_remaining_jd(self, parsed_jd: ParsedJD, result: MatchResult) -> ParsedJD:
        matched_skills = {match.skill for match in result.skill_matches}
        return parsed_jd.model_copy(
            update={
                "required": parsed_jd.required.model_copy(
                    update={
                        "skills": [
                            skill
                            for skill in parsed_jd.required.skills
                            if skill not in matched_skills
                        ]
                    }
                ),
                "preferred": parsed_jd.preferred.model_copy(
                    update={
                        "skills": [
                            skill
                            for skill in parsed_jd.preferred.skills
                            if skill not in matched_skills
                        ]
                    }
                ),
            }
        )

    def _merge_matches(
        self, matches_by_skill: dict[str, SkillMatch], new_matches: list[SkillMatch]
    ) -> None:
        for match in new_matches:
            existing = matches_by_skill.get(match.skill)
            if existing is None or self.PRIORITY.get(match.match_type, 0) > self.PRIORITY.get(
                existing.match_type, 0
            ):
                matches_by_skill[match.skill] = match

    @staticmethod
    def _ordered_matches(
        parsed_jd: ParsedJD,
        matches_by_skill: dict[str, SkillMatch],
    ) -> list[SkillMatch]:
        ordered_skills = [*parsed_jd.required.skills, *parsed_jd.preferred.skills]
        return [matches_by_skill[skill] for skill in ordered_skills if skill in matches_by_skill]

    def _calculate_overall(
        self,
        parsed_jd: ParsedJD,
        skill_matches: list[SkillMatch],
        experience_match_score: float,
        education_match_score: float,
    ) -> float:
        required_set = set(parsed_jd.required.skills)
        preferred_set = set(parsed_jd.preferred.skills)

        achieved = 0.0
        possible = (len(required_set) * self.REQUIRED_WEIGHTS["exact"]) + (
            len(preferred_set) * self.PREFERRED_WEIGHT
        )

        for match in skill_matches:
            if match.skill in required_set:
                achieved += self.REQUIRED_WEIGHTS.get(match.match_type, 0.0)
            elif match.skill in preferred_set:
                achieved += self.PREFERRED_WEIGHT

        if parsed_jd.required.experience_years is not None:
            possible += self.EXPERIENCE_FULL_WEIGHT
            if experience_match_score >= 100.0:
                achieved += self.EXPERIENCE_FULL_WEIGHT
            elif experience_match_score >= 80.0:
                achieved += self.EXPERIENCE_PARTIAL_WEIGHT

        if parsed_jd.required.education_level is not None:
            possible += self.EDUCATION_WEIGHT
            if education_match_score >= 100.0:
                achieved += self.EDUCATION_WEIGHT

        return round((achieved / possible) * 100, 2) if possible else 0.0
