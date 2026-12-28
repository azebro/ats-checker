from __future__ import annotations

import sys
from types import ModuleType
from typing import Any
from unittest.mock import Mock

import pytest

from ats_checker.core.models import (
    CandidateRecord,
    Certification,
    ContactInfo,
    EducationEntry,
    ExperienceSummary,
    ParsedJD,
    Preferences,
    Requirements,
    Skill,
    SkillMatch,
    WorkEntry,
)
from ats_checker.matchers.base import BaseMatcher
from ats_checker.matchers.combined_matcher import CombinedMatcher
from ats_checker.matchers.fuzzy_matcher import FuzzyMatcher
from ats_checker.matchers.keyword_matcher import KeywordMatcher
from ats_checker.matchers.semantic_matcher import SemanticMatcher
from ats_checker.pipeline.jobs import JobManager
from ats_checker.pipeline.orchestrator import PipelineOrchestrator
from ats_checker.pipeline.stage4_matching import JDMatchingStage
from ats_checker.taxonomy import ESCOIndex, SkillNormalizer

pytestmark = pytest.mark.unit


def make_candidate(
    *,
    skills: list[str] | None = None,
    summary: str = "Backend engineer with Python and API delivery experience.",
    experience_description: str = "Built APIs with Django and JavaScipt front ends.",
    experience_skills: list[str] | None = None,
    certifications: list[str] | None = None,
) -> CandidateRecord:
    return CandidateRecord(
        contact=ContactInfo(name="Jane Doe"),
        summary=summary,
        experience=[
            WorkEntry(
                title="Software Engineer",
                company="Example Ltd",
                description=experience_description,
                skills=experience_skills or [],
            )
        ],
        education=[
            EducationEntry(
                degree_type="Bachelor's degree",
                field="Computer Science",
                institution="University of Leeds",
            )
        ],
        skills=[Skill(name=name) for name in (skills or [])],
        certifications=[Certification(name=name) for name in (certifications or [])],
        total_experience=ExperienceSummary(years=5, months=0),
    )


def make_jd(
    *,
    required: list[str] | None = None,
    preferred: list[str] | None = None,
    responsibilities: list[str] | None = None,
    experience_years: int | None = None,
    education_level: str | None = None,
) -> ParsedJD:
    return ParsedJD(
        title="Software Engineer",
        required=Requirements(
            skills=required or [],
            experience_years=experience_years,
            education_level=education_level,
        ),
        preferred=Preferences(skills=preferred or []),
        responsibilities=responsibilities or [],
    )


class StubMatcher(BaseMatcher):
    def __init__(self, result) -> None:
        self.result = result

    def match(self, candidate: CandidateRecord, parsed_jd: ParsedJD):
        return self.result


def test_fuzzy_matcher_finds_near_match_skills() -> None:
    matcher = FuzzyMatcher(threshold=0.8, esco_index=ESCOIndex())
    candidate = make_candidate(skills=["JavaScipt"])
    parsed_jd = make_jd(required=["JavaScript"])

    result = matcher.match(candidate, parsed_jd)

    assert result.missing_required == []
    assert len(result.skill_matches) == 1
    assert result.skill_matches[0].skill == "JavaScript"
    assert result.skill_matches[0].match_type == "fuzzy"
    assert result.skill_matches[0].cv_location == "skills"
    assert result.skill_matches[0].confidence >= 0.8


def test_fuzzy_matcher_uses_esco_synonym_expansion(synthetic_esco_index: ESCOIndex) -> None:
    matcher = FuzzyMatcher(threshold=0.8, esco_index=synthetic_esco_index)
    candidate = make_candidate(skills=["JavaScript"])
    parsed_jd = make_jd(required=["JS"])

    result = matcher.match(candidate, parsed_jd)

    assert result.missing_required == []
    assert result.skill_matches[0].match_type == "synonym"
    assert result.skill_matches[0].confidence >= 0.8


def test_fuzzy_matcher_does_not_expand_unrelated_fuzzy_taxonomy_results() -> None:
    matcher = FuzzyMatcher(esco_index=ESCOIndex())
    assert matcher._expand_synonyms("QuantumFluxCapacitorDesign") == {"QuantumFluxCapacitorDesign"}


def test_fuzzy_matcher_respects_threshold_boundaries() -> None:
    candidate = make_candidate(skills=["JavaScipt"])
    parsed_jd = make_jd(required=["JavaScript"])

    permissive = FuzzyMatcher(threshold=0.8, esco_index=ESCOIndex()).match(candidate, parsed_jd)
    strict = FuzzyMatcher(threshold=0.98, esco_index=ESCOIndex()).match(candidate, parsed_jd)

    assert permissive.missing_required == []
    assert strict.missing_required == ["JavaScript"]


def test_orchestrator_normalizes_candidate_skills(synthetic_esco_index: ESCOIndex) -> None:
    orchestrator = PipelineOrchestrator(JobManager())
    orchestrator.skill_normalizer = SkillNormalizer(synthetic_esco_index)
    candidate = make_candidate(skills=[])
    candidate.skills = [
        Skill(name="K8s", proficiency="advanced"),
        Skill(name="Python"),
    ]

    normalized = orchestrator._normalize_skills(candidate)

    assert normalized.skills[0].canonical_name == "Kubernetes"
    assert normalized.skills[0].esco_uri == "http://data.europa.eu/esco/skill/kubernetes"
    assert normalized.skills[0].category == "IT"
    assert normalized.skills[0].proficiency == "advanced"
    assert normalized.skills[1].canonical_name == "Python"


def test_jd_matching_stage_normalizes_jd_skills_before_matching(
    synthetic_esco_index: ESCOIndex,
) -> None:
    stage = JDMatchingStage(esco_index=synthetic_esco_index)
    candidate = make_candidate(skills=["Kubernetes", "JavaScript"])

    result = stage.process(candidate, "Required: K8s\nPreferred: JS")

    assert result is not None
    assert result.missing_required == []
    assert result.missing_preferred == []
    assert {match.skill for match in result.skill_matches} == {"Kubernetes", "JavaScript"}


def test_keyword_matcher_prefers_canonical_name_for_esco_mapped_skills() -> None:
    candidate = make_candidate(skills=[])
    candidate.skills = [
        Skill(
            name="K8s",
            canonical_name="Kubernetes",
            esco_uri="http://data.europa.eu/esco/skill/kubernetes",
        )
    ]

    result = KeywordMatcher().match(candidate, make_jd(required=["Kubernetes"]))

    assert result.missing_required == []
    assert result.skill_matches[0].match_type == "exact"
    assert result.skill_matches[0].cv_location == "skills"


def test_fuzzy_matcher_prefers_canonical_name_for_esco_mapped_skills() -> None:
    matcher = FuzzyMatcher(threshold=0.8, esco_index=ESCOIndex())
    candidate = make_candidate(skills=[])
    candidate.skills = [
        Skill(
            name="K8s",
            canonical_name="Kubernetes",
            esco_uri="http://data.europa.eu/esco/skill/kubernetes",
        )
    ]

    location, score, matched_term = matcher._search_cv(candidate, {"Kubernetes"})

    assert location == "skills"
    assert score == 1.0
    assert matched_term == "Kubernetes"


def test_semantic_matcher_prefers_canonical_name_for_esco_mapped_skills() -> None:
    candidate = make_candidate(skills=[])
    candidate.skills = [
        Skill(
            name="K8s",
            canonical_name="Kubernetes",
            esco_uri="http://data.europa.eu/esco/skill/kubernetes",
        )
    ]

    assert ("skills", "Kubernetes") in SemanticMatcher._build_cv_segments(candidate)
    assert ("skills", "K8s") not in SemanticMatcher._build_cv_segments(candidate)


def test_semantic_matcher_returns_related_concept_matches() -> None:
    matcher = SemanticMatcher(threshold=0.5)
    matcher._model = object()
    candidate = make_candidate(skills=["Django", "React"], summary="")
    parsed_jd = make_jd(required=["Python"], responsibilities=["Build backend web services"])

    def fake_encode(texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0] for _ in texts]

    def fake_similarity(jd_embeddings: Any, cv_embeddings: Any) -> list[list[float]]:
        return [[0.82, 0.15, 0.20, 0.10]]

    matcher._encode = fake_encode
    matcher._compute_similarity = fake_similarity

    result = matcher.match(candidate, parsed_jd)

    assert result.missing_required == []
    assert len(result.skill_matches) == 1
    assert result.skill_matches[0].skill == "Python"
    assert result.skill_matches[0].match_type == "semantic"
    assert result.skill_matches[0].confidence == pytest.approx(0.82)
    assert result.skill_matches[0].cv_location == "skills"


def test_semantic_matcher_gracefully_falls_back_when_unavailable() -> None:
    matcher = SemanticMatcher()
    candidate = make_candidate(skills=["Python"])
    parsed_jd = make_jd(required=["Python"])

    matcher._load_attempted = True
    matcher._model = None

    result = matcher.match(candidate, parsed_jd)

    assert matcher.available is False
    assert result.skill_matches == []
    assert result.missing_required == []
    assert result.overall_match_pct == 0.0


@pytest.mark.parametrize(
    ("model_name", "expected_revision"),
    [
        ("all-MiniLM-L6-v2", "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"),
        ("custom/model", None),
    ],
)
def test_semantic_matcher_loads_expected_revision(
    monkeypatch: pytest.MonkeyPatch, model_name: str, expected_revision: str | None
) -> None:
    module = ModuleType("sentence_transformers")
    loader = Mock(return_value=object())
    module.__dict__["SentenceTransformer"] = loader
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)

    assert SemanticMatcher(model_name=model_name).available
    loader.assert_called_once_with(model_name, revision=expected_revision)


def test_combined_matcher_preserves_priority_ordering() -> None:
    candidate = make_candidate(skills=["Python", "JavaScript", "Docker"])
    parsed_jd = make_jd(required=["Python", "JS", "Terraform"], preferred=["Docker"])
    keyword_result = ParsedResultBuilder(
        skill_matches=[
            SkillMatch(skill="Python", match_type="exact", confidence=1.0, cv_location="skills"),
            SkillMatch(skill="Docker", match_type="exact", confidence=1.0, cv_location="skills"),
        ],
        missing_required=["JS", "Terraform"],
        missing_preferred=[],
    ).build()
    fuzzy_result = ParsedResultBuilder(
        skill_matches=[
            SkillMatch(skill="Python", match_type="fuzzy", confidence=0.91, cv_location="skills"),
            SkillMatch(skill="JS", match_type="synonym", confidence=0.97, cv_location="skills"),
        ],
        missing_required=["Terraform"],
        missing_preferred=[],
    ).build()
    semantic = SemanticMatcher()
    semantic._model = object()
    semantic_result = ParsedResultBuilder(
        skill_matches=[
            SkillMatch(
                skill="Python",
                match_type="semantic",
                confidence=0.7,
                cv_location="experience",
            ),
            SkillMatch(
                skill="JS",
                match_type="semantic",
                confidence=0.72,
                cv_location="experience",
            ),
            SkillMatch(
                skill="Terraform",
                match_type="semantic",
                confidence=0.68,
                cv_location="experience",
            ),
        ],
        missing_required=[],
        missing_preferred=[],
    ).build()
    semantic.match = lambda _candidate, _parsed_jd: semantic_result

    matcher = CombinedMatcher(
        keyword_matcher=StubMatcher(keyword_result),
        fuzzy_matcher=StubMatcher(fuzzy_result),
        semantic_matcher=semantic,
    )

    result = matcher.match(candidate, parsed_jd)

    match_types = {match.skill: match.match_type for match in result.skill_matches}
    assert match_types["Python"] == "exact"
    assert match_types["JS"] == "synonym"
    assert match_types["Terraform"] == "semantic"
    assert result.missing_required == []


def test_combined_matcher_calculates_weighted_overall_match_percentage() -> None:
    candidate = make_candidate(skills=["Python", "JavaScript", "Docker"])
    parsed_jd = make_jd(
        required=["Python", "JavaScript"],
        preferred=["Docker"],
        experience_years=5,
        education_level="Bachelor's degree",
    )
    keyword_result = ParsedResultBuilder(
        skill_matches=[
            SkillMatch(skill="Python", match_type="exact", confidence=1.0, cv_location="skills")
        ],
        missing_required=["JavaScript"],
        missing_preferred=["Docker"],
        experience_match_score=85.0,
        education_match_score=100.0,
    ).build()
    fuzzy_result = ParsedResultBuilder(
        skill_matches=[
            SkillMatch(
                skill="JavaScript",
                match_type="fuzzy",
                confidence=0.92,
                cv_location="experience",
            ),
            SkillMatch(skill="Docker", match_type="semantic", confidence=0.8, cv_location="skills"),
        ],
        missing_required=[],
        missing_preferred=[],
    ).build()

    matcher = CombinedMatcher(
        keyword_matcher=StubMatcher(keyword_result),
        fuzzy_matcher=StubMatcher(fuzzy_result),
        semantic_matcher=None,
    )

    result = matcher.match(candidate, parsed_jd)

    assert result.overall_match_pct == pytest.approx(86.36, rel=1e-3)
    assert result.experience_match_score == 85.0
    assert result.education_match_score == 100.0


def test_jd_matching_stage_returns_none_without_jd() -> None:
    stage = JDMatchingStage()
    candidate = make_candidate(skills=["Python"])

    assert stage.process(candidate, None) is None
    assert stage.run(candidate, None) is None


def test_matching_weight_calculation_for_overall_match_pct() -> None:
    matcher = CombinedMatcher(
        keyword_matcher=KeywordMatcher(),
        fuzzy_matcher=FuzzyMatcher(threshold=0.8, esco_index=ESCOIndex()),
        semantic_matcher=None,
    )
    candidate = make_candidate(
        skills=["Python", "JavaScipt"],
        experience_description="Built Django services and Docker deployments.",
    )
    parsed_jd = make_jd(required=["Python", "JavaScript"], preferred=["Docker"])

    result = matcher.match(candidate, parsed_jd)

    assert result.missing_required == []
    assert result.missing_preferred == []
    assert result.overall_match_pct == pytest.approx(93.33, rel=1e-3)


class ParsedResultBuilder:
    def __init__(
        self,
        *,
        skill_matches: list[SkillMatch] | None = None,
        missing_required: list[str] | None = None,
        missing_preferred: list[str] | None = None,
        experience_match_score: float = 0.0,
        education_match_score: float = 0.0,
    ) -> None:
        self.skill_matches = skill_matches or []
        self.missing_required = missing_required or []
        self.missing_preferred = missing_preferred or []
        self.experience_match_score = experience_match_score
        self.education_match_score = education_match_score

    def build(self):
        from ats_checker.core.models import MatchResult

        return MatchResult(
            skill_matches=self.skill_matches,
            missing_required=self.missing_required,
            missing_preferred=self.missing_preferred,
            experience_match_score=self.experience_match_score,
            education_match_score=self.education_match_score,
            overall_match_pct=0.0,
        )
