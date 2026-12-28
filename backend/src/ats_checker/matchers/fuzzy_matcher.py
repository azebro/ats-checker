from __future__ import annotations

import re

from rapidfuzz import fuzz

from ats_checker.core.models import CandidateRecord, MatchResult, ParsedJD, Skill, SkillMatch
from ats_checker.matchers.base import BaseMatcher
from ats_checker.taxonomy import ESCOIndex


class FuzzyMatcher(BaseMatcher):
    """RapidFuzz matcher with ESCO synonym expansion."""

    REQUIRED_MATCH_WEIGHT = 2.5
    PREFERRED_MATCH_WEIGHT = 1.5

    def __init__(self, threshold: float = 0.80, esco_index: ESCOIndex | None = None) -> None:
        self.threshold = threshold
        self.esco_index = esco_index or ESCOIndex()

    def match(self, candidate: CandidateRecord, parsed_jd: ParsedJD) -> MatchResult:
        fuzzy_matches: list[SkillMatch] = []
        missing_required: list[str] = []
        missing_preferred: list[str] = []

        for requirement in parsed_jd.required.skills:
            synonyms = self._expand_synonyms(requirement)
            location, score, matched_term = self._search_cv(candidate, synonyms)
            if location is not None and score >= self.threshold:
                fuzzy_matches.append(
                    SkillMatch(
                        skill=requirement,
                        match_type=(
                            "synonym"
                            if self._normalize(matched_term) != self._normalize(requirement)
                            and self._normalize(matched_term)
                            in {self._normalize(term) for term in synonyms}
                            else "fuzzy"
                        ),
                        confidence=score,
                        cv_location=location,
                        jd_requirement="required",
                    )
                )
            else:
                missing_required.append(requirement)

        for preference in parsed_jd.preferred.skills:
            synonyms = self._expand_synonyms(preference)
            location, score, matched_term = self._search_cv(candidate, synonyms)
            if location is not None and score >= self.threshold:
                fuzzy_matches.append(
                    SkillMatch(
                        skill=preference,
                        match_type=(
                            "synonym"
                            if self._normalize(matched_term) != self._normalize(preference)
                            and self._normalize(matched_term)
                            in {self._normalize(term) for term in synonyms}
                            else "fuzzy"
                        ),
                        confidence=score,
                        cv_location=location,
                        jd_requirement="preferred",
                    )
                )
            else:
                missing_preferred.append(preference)

        achieved = (
            (len(parsed_jd.required.skills) - len(missing_required)) * self.REQUIRED_MATCH_WEIGHT
        ) + (
            (len(parsed_jd.preferred.skills) - len(missing_preferred)) * self.PREFERRED_MATCH_WEIGHT
        )
        possible = (len(parsed_jd.required.skills) * self.REQUIRED_MATCH_WEIGHT) + (
            len(parsed_jd.preferred.skills) * self.PREFERRED_MATCH_WEIGHT
        )
        overall = round((achieved / possible) * 100, 2) if possible else 0.0

        return MatchResult(
            skill_matches=fuzzy_matches,
            missing_required=missing_required,
            missing_preferred=missing_preferred,
            experience_match_score=0.0,
            education_match_score=0.0,
            overall_match_pct=round(overall, 2),
        )

    def _fuzzy_score(self, query: str, candidate: str) -> float:
        """Return normalized rapidfuzz score from 0.0 to 1.0."""
        normalized_query = self._normalize(query)
        normalized_candidate = self._normalize(candidate)
        if not normalized_query or not normalized_candidate:
            return 0.0
        return fuzz.WRatio(normalized_query, normalized_candidate) / 100.0

    def _expand_synonyms(self, skill: str) -> set[str]:
        """Return the skill label plus known ESCO preferred and alternative labels."""
        expanded = {skill}
        key = skill.strip().lower()
        esco_skill = self.esco_index.get_by_label(key) or self.esco_index.get_by_alt(key)
        if esco_skill is not None:
            expanded.add(esco_skill.preferred_label)
            expanded.update(esco_skill.alt_labels)
        return {term for term in expanded if term and term.strip()}

    def _search_cv(
        self,
        candidate: CandidateRecord,
        terms: set[str],
    ) -> tuple[str | None, float, str]:
        """Search CV skills, experience, and certifications for the best fuzzy match."""
        search_space: list[tuple[str, str]] = []

        for skill in candidate.skills:
            skill_text = self._skill_text(skill)
            if skill_text:
                search_space.append(("skills", skill_text))

        for entry in candidate.experience:
            blob = " ".join(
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
            if blob:
                search_space.append(("experience", blob))

        for certification in candidate.certifications:
            blob = " ".join(filter(None, [certification.name, certification.issuer or ""]))
            if blob:
                search_space.append(("certifications", blob))

        best_location: str | None = None
        best_score = 0.0
        best_term = ""
        for term in terms:
            for location, text in search_space:
                score = self._fuzzy_score(term, text)
                if score > best_score:
                    best_location = location
                    best_score = score
                    best_term = term
        return best_location, best_score, best_term

    @staticmethod
    def _normalize(value: str) -> str:
        return re.sub(r"[^a-z0-9+#./]+", " ", value.lower()).strip()

    @staticmethod
    def _skill_text(skill: Skill) -> str:
        if skill.esco_uri and skill.canonical_name:
            return skill.canonical_name
        return skill.name or skill.canonical_name or ""
