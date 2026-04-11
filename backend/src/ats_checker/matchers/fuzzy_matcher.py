from __future__ import annotations

from difflib import SequenceMatcher

from ats_checker.core.models import CandidateRecord, MatchResult, ParsedJD, SkillMatch
from ats_checker.matchers.base import BaseMatcher


class FuzzyMatcher(BaseMatcher):
    """Simple fuzzy matcher using string similarity as a scaffold placeholder."""

    def match(self, candidate: CandidateRecord, parsed_jd: ParsedJD) -> MatchResult:
        candidate_names = [skill.name for skill in candidate.skills]
        fuzzy_matches: list[SkillMatch] = []
        missing_required: list[str] = []
        for requirement in parsed_jd.required.skills:
            score = max(
                (
                    SequenceMatcher(None, requirement.lower(), name.lower()).ratio()
                    for name in candidate_names
                ),
                default=0.0,
            )
            if score >= 0.8:
                fuzzy_matches.append(
                    SkillMatch(
                        skill=requirement,
                        match_type="fuzzy",
                        confidence=score,
                        cv_location="skills",
                        jd_requirement=requirement,
                    )
                )
            else:
                missing_required.append(requirement)
        overall = (
            100.0
            if not parsed_jd.required.skills
            else (
                (len(parsed_jd.required.skills) - len(missing_required))
                / len(parsed_jd.required.skills)
            )
            * 100
        )
        return MatchResult(
            skill_matches=fuzzy_matches,
            missing_required=missing_required,
            missing_preferred=[],
            experience_match_score=0.0,
            education_match_score=0.0,
            overall_match_pct=overall,
        )
