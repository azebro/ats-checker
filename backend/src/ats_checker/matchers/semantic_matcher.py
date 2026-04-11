from __future__ import annotations

from ats_checker.core.models import CandidateRecord, MatchResult, ParsedJD, SkillMatch
from ats_checker.matchers.base import BaseMatcher


class SemanticMatcher(BaseMatcher):
    """Token overlap stub representing future embedding-based matching."""

    def match(self, candidate: CandidateRecord, parsed_jd: ParsedJD) -> MatchResult:
        candidate_tokens = {
            token for skill in candidate.skills for token in skill.name.lower().split() if token
        }
        matches: list[SkillMatch] = []
        missing_required: list[str] = []
        for requirement in parsed_jd.required.skills:
            req_tokens = {token for token in requirement.lower().split() if token}
            confidence = len(candidate_tokens & req_tokens) / max(len(req_tokens), 1)
            if confidence >= 0.5:
                matches.append(
                    SkillMatch(
                        skill=requirement,
                        match_type="semantic",
                        confidence=confidence,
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
            skill_matches=matches,
            missing_required=missing_required,
            missing_preferred=[],
            experience_match_score=0.0,
            education_match_score=0.0,
            overall_match_pct=overall,
        )
