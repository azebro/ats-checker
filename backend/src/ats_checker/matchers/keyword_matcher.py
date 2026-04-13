from __future__ import annotations

import re

from ats_checker.core.models import CandidateRecord, MatchResult, ParsedJD, Skill, SkillMatch
from ats_checker.matchers.base import BaseMatcher


class KeywordMatcher(BaseMatcher):
    """Deterministic exact-match skill matcher."""

    def match(self, candidate: CandidateRecord, parsed_jd: ParsedJD) -> MatchResult:
        required = list(parsed_jd.required.skills)
        preferred = list(parsed_jd.preferred.skills)
        matched: list[SkillMatch] = []
        missing_required: list[str] = []
        missing_preferred: list[str] = []

        for requirement in required:
            locations = self._find_locations(requirement, candidate)
            if locations:
                matched.append(
                    SkillMatch(
                        skill=requirement,
                        match_type="exact",
                        confidence=1.0,
                        cv_location=",".join(locations),
                        jd_requirement="required",
                    )
                )
            else:
                missing_required.append(requirement)

        for preference in preferred:
            locations = self._find_locations(preference, candidate)
            if locations:
                matched.append(
                    SkillMatch(
                        skill=preference,
                        match_type="exact",
                        confidence=1.0,
                        cv_location=",".join(locations),
                        jd_requirement="preferred",
                    )
                )
            else:
                missing_preferred.append(preference)

        required_count = len(required)
        preferred_count = len(preferred)
        if required_count:
            overall = ((required_count - len(missing_required)) / required_count) * 100
        elif preferred_count:
            overall = ((preferred_count - len(missing_preferred)) / preferred_count) * 100
        else:
            overall = 0.0

        return MatchResult(
            skill_matches=matched,
            missing_required=missing_required,
            missing_preferred=missing_preferred,
            experience_match_score=self._score_experience(candidate, parsed_jd),
            education_match_score=self._score_education(candidate, parsed_jd),
            overall_match_pct=round(overall, 2),
        )

    def _find_locations(self, requirement: str, candidate: CandidateRecord) -> list[str]:
        normalized_requirement = self._normalize(requirement)
        if not normalized_requirement:
            return []

        locations: list[str] = []
        if any(
            self._normalize(self._skill_text(skill)) == normalized_requirement
            for skill in candidate.skills
        ):
            locations.append("skills")

        experience_blobs = [
            " ".join(
                filter(
                    None,
                    [
                        entry.title or "",
                        entry.company or "",
                        entry.description,
                        " ".join(entry.skills),
                    ],
                )
            )
            for entry in candidate.experience
        ]
        if any(self._contains_phrase(blob, normalized_requirement) for blob in experience_blobs):
            locations.append("experience")

        certification_blobs = [cert.name for cert in candidate.certifications]
        if any(self._contains_phrase(blob, normalized_requirement) for blob in certification_blobs):
            locations.append("certifications")

        return locations

    @staticmethod
    def _normalize(value: str) -> str:
        return re.sub(r"[^a-z0-9+#./]+", " ", value.lower()).strip()

    @staticmethod
    def _skill_text(skill: Skill) -> str:
        if skill.esco_uri and skill.canonical_name:
            return skill.canonical_name
        return skill.name or skill.canonical_name or ""

    def _contains_phrase(self, text: str, normalized_requirement: str) -> bool:
        normalized_text = self._normalize(text)
        if not normalized_text:
            return False
        pattern = re.compile(rf"(?<!\w){re.escape(normalized_requirement)}(?!\w)")
        return pattern.search(normalized_text) is not None

    def _score_experience(self, candidate: CandidateRecord, parsed_jd: ParsedJD) -> float:
        required_years = parsed_jd.required.experience_years
        if required_years is None or required_years <= 0:
            return 100.0

        candidate_years = (
            candidate.total_experience.years + (candidate.total_experience.months / 12)
        )
        if candidate_years <= 0:
            return 0.0
        return round(min((candidate_years / required_years) * 100, 100.0), 2)

    def _score_education(self, candidate: CandidateRecord, parsed_jd: ParsedJD) -> float:
        required_level = parsed_jd.required.education_level
        if required_level is None:
            return 100.0

        candidate_rank = max(
            (self._education_rank(entry.degree_type or "") for entry in candidate.education),
            default=0,
        )
        required_rank = self._education_rank(required_level)
        return 100.0 if candidate_rank >= required_rank and required_rank > 0 else 0.0

    @staticmethod
    def _education_rank(value: str) -> int:
        lowered = value.lower()
        if any(token in lowered for token in ("phd", "doctorate", "dphil")):
            return 4
        if any(token in lowered for token in ("master", "msc", "m.sc", "ma")):
            return 3
        if any(token in lowered for token in ("bachelor", "bsc", "b.sc", "ba")):
            return 2
        if any(token in lowered for token in ("a-level", "gcse", "hnd", "hnc", "nvq", "rqf")):
            return 1
        return 0
