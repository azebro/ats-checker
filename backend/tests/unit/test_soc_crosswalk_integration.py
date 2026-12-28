from __future__ import annotations

import pytest

from ats_checker.core.models import (
    CandidateRecord,
    ContactInfo,
    EducationEntry,
    ExperienceSummary,
    ParsedJD,
    Preferences,
    Requirements,
    Skill,
    WorkEntry,
)
from ats_checker.pipeline.stage4_matching import JDMatchingStage
from ats_checker.taxonomy import CrosswalkRepository, ESCOIndex, SkillNormalizer, UKSOCIndex

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def esco_index(synthetic_esco_index: ESCOIndex) -> ESCOIndex:
    return synthetic_esco_index


@pytest.fixture
def soc_index() -> UKSOCIndex:
    return UKSOCIndex()


@pytest.fixture
def crosswalk() -> CrosswalkRepository:
    return CrosswalkRepository()


@pytest.fixture
def normalizer(esco_index: ESCOIndex) -> SkillNormalizer:
    return SkillNormalizer(esco_index)


def _make_candidate(
    *,
    titles: list[str] | None = None,
    soc_codes: list[str | None] | None = None,
    skills: list[str] | None = None,
) -> CandidateRecord:
    experience: list[WorkEntry] = []
    title_list = titles if titles is not None else ["Software Developer"]
    code_list = soc_codes if soc_codes is not None else [None] * len(title_list)
    for title, code in zip(title_list, code_list, strict=False):
        experience.append(
            WorkEntry(
                title=title,
                company="TestCo",
                start="Jan 2020",
                end="Dec 2023",
                description="Worked on things.",
                soc_code=code,
            )
        )
    return CandidateRecord(
        contact=ContactInfo(name="Jane Doe", email="j@example.com"),
        summary="Engineer.",
        experience=experience,
        education=[EducationEntry(degree_type="BSc", field="CS", institution="Uni")],
        skills=[Skill(name=s) for s in (skills or ["Python", "SQL"])],
        total_experience=ExperienceSummary(years=4, months=0),
    )


# ---------------------------------------------------------------------------
# UK SOC 2020 — UKSOCIndex
# ---------------------------------------------------------------------------


class TestUKSOCIndex:
    def test_lookup_known_code(self, soc_index: UKSOCIndex) -> None:
        occ = soc_index.lookup("2136")
        assert occ is not None
        assert occ.title == "IT quality and testing professionals"

    def test_lookup_unknown_returns_none(self, soc_index: UKSOCIndex) -> None:
        assert soc_index.lookup("9999") is None

    def test_search_software_developer(self, soc_index: UKSOCIndex) -> None:
        results = soc_index.search("Software Developer")
        assert len(results) >= 1
        codes = {r.code for r in results}
        assert "2134" in codes

    def test_search_nurse(self, soc_index: UKSOCIndex) -> None:
        results = soc_index.search("Nurse")
        assert len(results) >= 1

    def test_search_empty_returns_empty(self, soc_index: UKSOCIndex) -> None:
        assert soc_index.search("") == []

    def test_get_group(self, soc_index: UKSOCIndex) -> None:
        group2 = soc_index.get_group("2")
        assert len(group2) > 0
        assert all(o.group == "2" for o in group2)

    def test_major_group_name(self) -> None:
        name = UKSOCIndex.major_group_name("2")
        assert name == "Professional occupations"

    def test_major_group_name_unknown(self) -> None:
        assert UKSOCIndex.major_group_name("0") is None


# ---------------------------------------------------------------------------
# CrosswalkRepository
# ---------------------------------------------------------------------------


class TestCrosswalkRepository:
    def test_map_soc_to_esco(self, crosswalk: CrosswalkRepository) -> None:
        mappings = crosswalk.map_soc_to_esco("2136")
        assert len(mappings) > 0
        uris = {m.esco_uri for m in mappings}
        assert any("python" in uri for uri in uris)

    def test_map_esco_to_soc(self, crosswalk: CrosswalkRepository) -> None:
        mappings = crosswalk.map_esco_to_soc("http://data.europa.eu/esco/skill/python")
        assert len(mappings) > 0
        codes = {m.soc_code for m in mappings}
        assert "2136" in codes

    def test_map_unknown_soc_returns_empty(self, crosswalk: CrosswalkRepository) -> None:
        assert crosswalk.map_soc_to_esco("0000") == []

    def test_get_mappings_by_confidence(self, crosswalk: CrosswalkRepository) -> None:
        high_conf = crosswalk.get_mappings_by_confidence(0.90)
        assert all(m.confidence >= 0.90 for m in high_conf)


# ---------------------------------------------------------------------------
# Crosswalk enrichment in JDMatchingStage
# ---------------------------------------------------------------------------


class TestCrosswalkEnrichment:
    def test_legacy_crosswalk_does_not_resolve_against_official_esco(self) -> None:
        index = ESCOIndex()
        mappings = CrosswalkRepository().map_soc_to_esco("2136")
        assert mappings
        assert all(index.lookup_uri(mapping.esco_uri) is None for mapping in mappings)
        stage = JDMatchingStage(esco_index=index, crosswalk=CrosswalkRepository())
        parsed_jd = ParsedJD(title="Developer", required=Requirements(skills=["Python"]))
        assert (
            stage._enrich_from_crosswalk(_make_candidate(soc_codes=["2136"]), parsed_jd)
            == parsed_jd
        )

    def test_enrichment_adds_preferred_skills(
        self,
        esco_index: ESCOIndex,
        normalizer: SkillNormalizer,
        crosswalk: CrosswalkRepository,
    ) -> None:
        stage = JDMatchingStage(
            esco_index=esco_index,
            skill_normalizer=normalizer,
            crosswalk=crosswalk,
        )
        candidate = _make_candidate(
            titles=["Software Developer"],
            soc_codes=["2136"],
            skills=["Python"],
        )
        parsed_jd = ParsedJD(
            title="Developer",
            required=Requirements(skills=["Python"]),
            preferred=Preferences(skills=["Docker"]),
        )

        enriched = stage._enrich_from_crosswalk(candidate, parsed_jd)

        # Crosswalk should add occupation-relevant skills as nice_to_have
        all_nice = [s.lower() for s in enriched.preferred.nice_to_have]
        # SOC 2136 maps to several IT skills in the seed data
        assert len(all_nice) > 0

    def test_enrichment_no_crosswalk_is_noop(
        self,
        esco_index: ESCOIndex,
        normalizer: SkillNormalizer,
    ) -> None:
        stage = JDMatchingStage(
            esco_index=esco_index,
            skill_normalizer=normalizer,
            crosswalk=None,
        )
        candidate = _make_candidate(soc_codes=["2136"])
        parsed_jd = ParsedJD(
            title="Developer",
            required=Requirements(skills=["Python"]),
        )

        enriched = stage._enrich_from_crosswalk(candidate, parsed_jd)
        assert enriched == parsed_jd

    def test_enrichment_no_soc_codes_is_noop(
        self,
        esco_index: ESCOIndex,
        normalizer: SkillNormalizer,
        crosswalk: CrosswalkRepository,
    ) -> None:
        stage = JDMatchingStage(
            esco_index=esco_index,
            skill_normalizer=normalizer,
            crosswalk=crosswalk,
        )
        candidate = _make_candidate(soc_codes=[None])
        parsed_jd = ParsedJD(
            title="Developer",
            required=Requirements(skills=["Python"]),
        )

        enriched = stage._enrich_from_crosswalk(candidate, parsed_jd)
        assert enriched.preferred.nice_to_have == []

    def test_enrichment_skips_duplicate_skills(
        self,
        esco_index: ESCOIndex,
        normalizer: SkillNormalizer,
        crosswalk: CrosswalkRepository,
    ) -> None:
        stage = JDMatchingStage(
            esco_index=esco_index,
            skill_normalizer=normalizer,
            crosswalk=crosswalk,
        )
        candidate = _make_candidate(soc_codes=["2136"])
        # Python is already in required, so crosswalk should not add it again
        parsed_jd = ParsedJD(
            title="Developer",
            required=Requirements(skills=["Python", "JavaScript"]),
        )

        enriched = stage._enrich_from_crosswalk(candidate, parsed_jd)
        nice_lower = [s.lower() for s in enriched.preferred.nice_to_have]
        assert "python" not in nice_lower
        assert "javascript" not in nice_lower


# ---------------------------------------------------------------------------
# Occupation classification (orchestrator._classify_occupations)
# ---------------------------------------------------------------------------


class TestOccupationClassification:
    def test_classify_assigns_soc_codes(self, soc_index: UKSOCIndex) -> None:
        from ats_checker.pipeline.orchestrator import PipelineOrchestrator

        orch = PipelineOrchestrator.__new__(PipelineOrchestrator)
        orch.soc_index = soc_index

        candidate = _make_candidate(
            titles=["Software Developer", "Nurse"],
        )

        result = orch._classify_occupations(candidate)

        assert result.experience[0].soc_code is not None
        assert result.experience[0].soc_code == "2134"
        assert result.experience[1].soc_code is not None

    def test_classify_skips_already_classified(self, soc_index: UKSOCIndex) -> None:
        from ats_checker.pipeline.orchestrator import PipelineOrchestrator

        orch = PipelineOrchestrator.__new__(PipelineOrchestrator)
        orch.soc_index = soc_index

        candidate = _make_candidate(
            titles=["Random Title"],
            soc_codes=["1111"],
        )

        result = orch._classify_occupations(candidate)
        assert result.experience[0].soc_code == "1111"

    def test_classify_skips_empty_titles(self, soc_index: UKSOCIndex) -> None:
        from ats_checker.pipeline.orchestrator import PipelineOrchestrator

        orch = PipelineOrchestrator.__new__(PipelineOrchestrator)
        orch.soc_index = soc_index

        candidate = _make_candidate(titles=[])

        result = orch._classify_occupations(candidate)
        assert result.experience == []

    def test_classify_none_title_is_skipped(self, soc_index: UKSOCIndex) -> None:
        from ats_checker.pipeline.orchestrator import PipelineOrchestrator

        orch = PipelineOrchestrator.__new__(PipelineOrchestrator)
        orch.soc_index = soc_index

        candidate = CandidateRecord(
            experience=[
                WorkEntry(title=None, company="Co"),
            ],
        )

        result = orch._classify_occupations(candidate)
        assert result.experience[0].soc_code is None
