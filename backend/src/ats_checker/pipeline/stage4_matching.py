from __future__ import annotations

import logging

from ats_checker.core.errors import ProviderError
from ats_checker.core.models import CandidateRecord, MatchResult, ParsedJD
from ats_checker.llm.azure_foundry import AzureFoundryExtractor
from ats_checker.matchers.combined_matcher import CombinedMatcher
from ats_checker.matchers.fuzzy_matcher import FuzzyMatcher
from ats_checker.matchers.jd_parser import BasicJDParser
from ats_checker.matchers.keyword_matcher import KeywordMatcher
from ats_checker.matchers.semantic_matcher import SemanticMatcher
from ats_checker.taxonomy import CrosswalkRepository, ESCOIndex, SkillNormalizer

logger = logging.getLogger(__name__)


class JDMatchingStage:
    """Stage 4 — parse a JD and run the combined JD matching pipeline."""

    def __init__(
        self,
        *,
        esco_index: ESCOIndex | None = None,
        skill_normalizer: SkillNormalizer | None = None,
        crosswalk: CrosswalkRepository | None = None,
        llm_jd_parser: AzureFoundryExtractor | None = None,
    ) -> None:
        self.esco_index = esco_index or ESCOIndex()
        self.skill_normalizer = skill_normalizer or SkillNormalizer(self.esco_index)
        self.crosswalk = crosswalk
        self.parser = BasicJDParser()
        self.llm_jd_parser = llm_jd_parser or AzureFoundryExtractor()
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

        # Try LLM first — it handles unstructured JDs far better than
        # the deterministic parser which only recognises rigid heading patterns.
        parsed_jd = self._try_llm_parse(jd_text)
        parser_used = "llm"

        if parsed_jd is None:
            parsed_jd = self.parser.parse(jd_text)
            parser_used = "deterministic"

        total_skills = len(parsed_jd.required.skills) + len(parsed_jd.preferred.skills)
        logger.info(
            "JD parsed (%s): %d required skills, %d preferred skills, experience=%s",
            parser_used,
            len(parsed_jd.required.skills),
            len(parsed_jd.preferred.skills),
            parsed_jd.required.experience_years,
        )
        if total_skills == 0:
            logger.warning("JD parser (%s) extracted 0 skills from JD text", parser_used)

        candidate = candidate.model_copy(
            update={
                "skills": [
                    skill
                    if skill.canonical_name
                    else self.skill_normalizer.normalize(skill.name).model_copy(
                        update={"proficiency": skill.proficiency}
                    )
                    for skill in candidate.skills
                ]
            }
        )
        parsed_jd = self._normalize_parsed_jd(parsed_jd)
        parsed_jd = self._enrich_from_crosswalk(candidate, parsed_jd)
        return self.matcher.match(candidate, parsed_jd)

    def _try_llm_parse(self, jd_text: str) -> ParsedJD | None:
        try:
            result = self.llm_jd_parser.parse(jd_text)
            if result.validated_output is not None:
                total = len(result.validated_output.required.skills) + len(
                    result.validated_output.preferred.skills
                )
                logger.info(
                    "LLM JD parsing succeeded: %d total skills, tokens=%d, cost=$%.4f",
                    total,
                    result.token_usage,
                    result.cost_usd,
                )
                return result.validated_output
            logger.warning("LLM JD parsing returned no structured output")
        except ProviderError as exc:
            logger.error("LLM JD parsing FAILED: %s", exc)
        return None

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

    def _enrich_from_crosswalk(self, candidate: CandidateRecord, parsed_jd: ParsedJD) -> ParsedJD:
        """Add occupation-typical skills from the crosswalk as preferred skills.

        For each SOC-classified work entry, look up related ESCO skills via
        the crosswalk and add high-confidence matches as preferred ("nice to
        have") skills on the JD.  This improves gap analysis by surfacing
        occupation-relevant skills the candidate may be missing.
        """
        if self.crosswalk is None:
            return parsed_jd

        soc_codes: set[str] = set()
        for entry in candidate.experience:
            if entry.soc_code:
                soc_codes.add(entry.soc_code)

        if not soc_codes:
            return parsed_jd

        existing: set[str] = {s.lower() for s in parsed_jd.required.skills}
        existing |= {s.lower() for s in parsed_jd.preferred.skills}
        existing |= {s.lower() for s in parsed_jd.preferred.nice_to_have}

        extra_skills: list[str] = []
        for soc_code in soc_codes:
            mappings = self.crosswalk.map_soc_to_esco(soc_code)
            for mapping in mappings:
                if mapping.confidence < 0.70 or mapping.reviewer_status == "rejected":
                    continue
                skill = self.esco_index.lookup_uri(mapping.esco_uri)
                if skill is None:
                    continue
                label = skill.preferred_label
                if label.lower() not in existing:
                    existing.add(label.lower())
                    extra_skills.append(label)

        if not extra_skills:
            return parsed_jd

        logger.info(
            "Crosswalk enrichment: added %d occupation-relevant preferred skills from %d SOC codes",
            len(extra_skills),
            len(soc_codes),
        )
        return parsed_jd.model_copy(
            update={
                "preferred": parsed_jd.preferred.model_copy(
                    update={
                        "nice_to_have": parsed_jd.preferred.nice_to_have + extra_skills,
                    }
                ),
            }
        )
