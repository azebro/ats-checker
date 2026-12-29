from __future__ import annotations

import pytest

from ats_checker.taxonomy.crosswalk import CrosswalkMapping, CrosswalkRepository
from ats_checker.taxonomy.esco_index import ESCOIndex, ESCOSkill
from ats_checker.taxonomy.normalizer import SkillNormalizer
from ats_checker.taxonomy.uk_soc import SOCOccupation, UKSOCIndex

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def esco_index(synthetic_esco_index: ESCOIndex) -> ESCOIndex:
    return synthetic_esco_index


@pytest.fixture(scope="module")
def soc_index() -> UKSOCIndex:
    return UKSOCIndex()


@pytest.fixture(scope="module")
def crosswalk() -> CrosswalkRepository:
    return CrosswalkRepository()


@pytest.fixture(scope="module")
def normalizer(esco_index: ESCOIndex) -> SkillNormalizer:
    return SkillNormalizer(esco_index)


# ---------------------------------------------------------------------------
# ESCO Index
# ---------------------------------------------------------------------------


class TestESCOExactSearch:
    def test_exact_preferred_label(self, esco_index: ESCOIndex) -> None:
        results = esco_index.search("Python")
        assert len(results) == 1
        assert results[0].preferred_label == "Python"
        assert results[0].uri == "http://data.europa.eu/esco/skill/python"

    def test_exact_preferred_label_case_insensitive(
        self,
        esco_index: ESCOIndex,
    ) -> None:
        results = esco_index.search("python")
        assert len(results) == 1
        assert results[0].preferred_label == "Python"

    def test_exact_alt_label(self, esco_index: ESCOIndex) -> None:
        results = esco_index.search("JS")
        assert len(results) == 1
        assert results[0].preferred_label == "JavaScript"

    def test_empty_query_returns_empty(self, esco_index: ESCOIndex) -> None:
        assert esco_index.search("") == []
        assert esco_index.search("   ") == []


class TestESCOFuzzySearch:
    def test_fuzzy_result_uses_skill_owning_the_matching_label(self) -> None:
        index = ESCOIndex(
            [
                ESCOSkill(uri="a", preferred_label="Python"),
                ESCOSkill(uri="b", preferred_label="unrelated", alt_labels=["Python"]),
            ]
        )
        assert index.search("Pythn", limit=1)[0].uri == "a"

    def test_misspelling_returns_result(self, esco_index: ESCOIndex) -> None:
        results = esco_index.search("Kuberntes")
        assert len(results) >= 1
        assert results[0].preferred_label == "Kubernetes"

    def test_partial_match(self, esco_index: ESCOIndex) -> None:
        results = esco_index.search("project manag")
        assert len(results) >= 1
        labels = [r.preferred_label for r in results]
        assert "project management" in labels

    def test_limit_respected(self, esco_index: ESCOIndex) -> None:
        results = esco_index.search("engineering", limit=3)
        assert len(results) <= 3


class TestESCOSynonymLookup:
    def test_synonyms_for_known_skill(self, esco_index: ESCOIndex) -> None:
        synonyms = esco_index.get_synonyms("Docker")
        assert "Docker containers" in synonyms
        assert "containerisation" in synonyms

    def test_synonyms_via_alt_label(self, esco_index: ESCOIndex) -> None:
        synonyms = esco_index.get_synonyms("K8s")
        assert "container orchestration" in synonyms

    def test_synonyms_for_unknown_skill(self, esco_index: ESCOIndex) -> None:
        assert esco_index.get_synonyms("nonexistent_skill_xyz") == []


class TestESCOURILookup:
    def test_known_uri(self, esco_index: ESCOIndex) -> None:
        skill = esco_index.lookup_uri(
            "http://data.europa.eu/esco/skill/python",
        )
        assert skill is not None
        assert skill.preferred_label == "Python"

    def test_unknown_uri(self, esco_index: ESCOIndex) -> None:
        assert esco_index.lookup_uri("http://example.com/nope") is None


class TestESCORelated:
    def test_related_returns_same_category(self, esco_index: ESCOIndex) -> None:
        related = esco_index.get_related(
            "http://data.europa.eu/esco/skill/python",
        )
        assert len(related) > 0
        categories = {s.category for s in related}
        assert categories == {"IT"}

    def test_related_excludes_self(self, esco_index: ESCOIndex) -> None:
        uri = "http://data.europa.eu/esco/skill/python"
        related = esco_index.get_related(uri)
        uris = [s.uri for s in related]
        assert uri not in uris


# ---------------------------------------------------------------------------
# UK SOC Index
# ---------------------------------------------------------------------------


class TestUKSOCLookup:
    def test_valid_code(self, soc_index: UKSOCIndex) -> None:
        occ = soc_index.lookup("2136")
        assert occ is not None
        assert occ.title == "IT quality and testing professionals"
        assert occ.group == "2"

    def test_unknown_code(self, soc_index: UKSOCIndex) -> None:
        assert soc_index.lookup("9999") is None

    def test_whitespace_handling(self, soc_index: UKSOCIndex) -> None:
        occ = soc_index.lookup("  2136  ")
        assert occ is not None


class TestUKSOCSearch:
    def test_exact_title_match(self, soc_index: UKSOCIndex) -> None:
        results = soc_index.search("Registered community nurses")
        assert len(results) >= 1
        titles = [r.title for r in results]
        assert "Registered community nurses" in titles

    def test_fuzzy_title_match(self, soc_index: UKSOCIndex) -> None:
        results = soc_index.search("software developer")
        assert len(results) >= 1
        assert any("software" in r.title.lower() for r in results)

    def test_empty_query(self, soc_index: UKSOCIndex) -> None:
        assert soc_index.search("") == []


class TestUKSOCGroupFilter:
    def test_known_group(self, soc_index: UKSOCIndex) -> None:
        group_2 = soc_index.get_group("2")
        assert len(group_2) > 0
        assert all(occ.group == "2" for occ in group_2)

    def test_unknown_group(self, soc_index: UKSOCIndex) -> None:
        assert soc_index.get_group("0") == []

    def test_all_nine_groups_populated(self, soc_index: UKSOCIndex) -> None:
        for g in "123456789":
            assert len(soc_index.get_group(g)) > 0, f"Group {g} is empty"


# ---------------------------------------------------------------------------
# Crosswalk
# ---------------------------------------------------------------------------


class TestCrosswalkSOCToESCO:
    def test_mapped_soc_code(self, crosswalk: CrosswalkRepository) -> None:
        mappings = crosswalk.map_soc_to_esco("2136")
        assert len(mappings) > 0
        uris = [m.esco_uri for m in mappings]
        assert "http://data.europa.eu/esco/skill/python" in uris

    def test_unmapped_soc_code(self, crosswalk: CrosswalkRepository) -> None:
        assert crosswalk.map_soc_to_esco("9999") == []


class TestCrosswalkESCOToSOC:
    def test_mapped_esco_uri(self, crosswalk: CrosswalkRepository) -> None:
        mappings = crosswalk.map_esco_to_soc(
            "http://data.europa.eu/esco/skill/python",
        )
        assert len(mappings) >= 1
        codes = [m.soc_code for m in mappings]
        assert "2136" in codes

    def test_unmapped_esco_uri(self, crosswalk: CrosswalkRepository) -> None:
        assert crosswalk.map_esco_to_soc("http://example.com/nope") == []


class TestCrosswalkConfidenceFilter:
    def test_high_confidence_filter(
        self,
        crosswalk: CrosswalkRepository,
    ) -> None:
        high = crosswalk.get_mappings_by_confidence(0.90)
        assert len(high) > 0
        assert all(m.confidence >= 0.90 for m in high)

    def test_low_threshold_returns_all(
        self,
        crosswalk: CrosswalkRepository,
    ) -> None:
        all_mappings = crosswalk.get_mappings_by_confidence(0.0)
        assert len(all_mappings) > 10

    def test_impossible_threshold_returns_empty(
        self,
        crosswalk: CrosswalkRepository,
    ) -> None:
        assert crosswalk.get_mappings_by_confidence(1.01) == []


class TestExternalTaxonomyConstruction:
    def test_esco_index_accepts_external_data(self) -> None:
        index = ESCOIndex(
            [
                ESCOSkill(
                    uri="http://data.europa.eu/esco/skill/pyspark",
                    preferred_label="PySpark",
                    alt_labels=["Spark with Python"],
                    category="IT",
                    description="Build distributed data pipelines.",
                ),
            ]
        )

        result = index.search("Spark with Python")

        assert len(index.skills) == 1
        assert result[0].preferred_label == "PySpark"

    def test_soc_index_accepts_external_data(self) -> None:
        index = UKSOCIndex(
            [
                SOCOccupation(
                    code="3550",
                    title="Data quality specialists",
                    group="3",
                    description="Maintain high-quality business data.",
                ),
            ]
        )

        occupation = index.lookup("3550")

        assert occupation is not None
        assert occupation.title == "Data quality specialists"

    def test_crosswalk_repository_accepts_external_data(self) -> None:
        repository = CrosswalkRepository(
            [
                CrosswalkMapping(
                    soc_code="3550",
                    esco_uri="http://data.europa.eu/esco/skill/data-quality",
                    relation_type="exact",
                    confidence=0.94,
                    provenance="llm-generated",
                    reviewer_status="pending",
                ),
            ]
        )

        mappings = repository.map_soc_to_esco("3550")

        assert len(repository.mappings) == 1
        assert mappings[0].esco_uri.endswith("/data-quality")


# ---------------------------------------------------------------------------
# Normalizer
# ---------------------------------------------------------------------------


class TestNormalizerExactMatch:
    def test_exact_preferred_label(self, normalizer: SkillNormalizer) -> None:
        result = normalizer.normalize("Python")
        assert result.canonical_name == "Python"
        assert result.esco_uri == "http://data.europa.eu/esco/skill/python"
        assert result.category == "IT"

    def test_case_insensitive(self, normalizer: SkillNormalizer) -> None:
        result = normalizer.normalize("python")
        assert result.canonical_name == "Python"
        assert result.esco_uri is not None


class TestNormalizerSynonymMatch:
    def test_alt_label_match(self, normalizer: SkillNormalizer) -> None:
        result = normalizer.normalize("K8s")
        assert result.canonical_name == "Kubernetes"
        assert result.esco_uri == "http://data.europa.eu/esco/skill/kubernetes"

    def test_another_alt_label(self, normalizer: SkillNormalizer) -> None:
        result = normalizer.normalize("Scrum")
        assert result.canonical_name == "Agile methodology"


class TestNormalizerFuzzyMatch:
    def test_misspelling_resolves(self, normalizer: SkillNormalizer) -> None:
        result = normalizer.normalize("Javascrpt")
        assert result.canonical_name == "JavaScript"
        assert result.esco_uri is not None

    def test_partial_match(self, normalizer: SkillNormalizer) -> None:
        result = normalizer.normalize("data analytic")
        assert result.esco_uri is not None


class TestNormalizerBatch:
    def test_batch_normalization(self, normalizer: SkillNormalizer) -> None:
        results = normalizer.normalize_batch(["Python", "K8s", "SQL"])
        assert len(results) == 3
        assert results[0].canonical_name == "Python"
        assert results[1].canonical_name == "Kubernetes"
        assert results[2].canonical_name == "SQL"


class TestNormalizerUnknownSkill:
    def test_unknown_skill_returns_lowered(
        self,
        normalizer: SkillNormalizer,
    ) -> None:
        result = normalizer.normalize("QuantumFluxCapacitorDesign")
        assert result.esco_uri is None
        assert result.canonical_name == "quantumfluxcapacitordesign"

    def test_empty_string(self, normalizer: SkillNormalizer) -> None:
        result = normalizer.normalize("")
        assert result.name == ""


class TestMatchConfidence:
    def test_exact_match_is_1(self) -> None:
        assert SkillNormalizer.get_match_confidence("Python", "Python") == 1.0

    def test_case_difference_is_1(self) -> None:
        assert SkillNormalizer.get_match_confidence("python", "Python") == 1.0

    def test_different_strings_below_1(self) -> None:
        score = SkillNormalizer.get_match_confidence("Pytho", "Python")
        assert 0.5 < score < 1.0
