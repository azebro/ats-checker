from __future__ import annotations

import csv
from pathlib import Path

import pytest

from ats_checker.taxonomy import SkillNormalizer, TaxonomyLoader
from ats_checker.taxonomy.crosswalk import CrosswalkRepository
from ats_checker.taxonomy.esco_index import ESCOIndex, load_esco_skills
from ats_checker.taxonomy.uk_soc import UKSOCIndex

pytestmark = pytest.mark.unit


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def taxonomy_fixture_dir(tmp_path: Path) -> Path:
    data_dir = tmp_path / "taxonomy"
    data_dir.mkdir()

    _write_csv(
        data_dir / "esco_skills.csv",
        ["uri", "preferred_label", "alt_labels", "category", "description"],
        [
            {
                "uri": "http://data.europa.eu/esco/skill/python",
                "preferred_label": "Python",
                "alt_labels": "Python 3|Python programming",
                "category": "IT",
                "description": "Write Python code.",
            },
            {
                "uri": "http://data.europa.eu/esco/skill/power-bi",
                "preferred_label": "Power BI",
                "alt_labels": "Business intelligence|BI dashboards",
                "category": "Business",
                "description": "Build interactive dashboards.",
            },
            {
                "uri": "http://data.europa.eu/esco/skill/patient-care",
                "preferred_label": "patient care",
                "alt_labels": "clinical care|bedside care",
                "category": "Healthcare",
                "description": "Support patient wellbeing and treatment.",
            },
        ],
    )
    _write_csv(
        data_dir / "uk_soc_2020.csv",
        ["code", "title", "group", "description"],
        [
            {
                "code": "1111",
                "title": "Chief executives",
                "group": "1",
                "description": "Lead organisations.",
            },
            {
                "code": "2111",
                "title": "Chemical scientists",
                "group": "2",
                "description": "Study chemistry.",
            },
            {
                "code": "3111",
                "title": "Laboratory technicians",
                "group": "3",
                "description": "Perform lab work.",
            },
            {
                "code": "4111",
                "title": "Administrative officers",
                "group": "4",
                "description": "Support administration.",
            },
            {
                "code": "5111",
                "title": "Farmers",
                "group": "5",
                "description": "Manage farms.",
            },
            {
                "code": "6111",
                "title": "Nursing auxiliaries",
                "group": "6",
                "description": "Assist nurses.",
            },
            {
                "code": "7111",
                "title": "Retail assistants",
                "group": "7",
                "description": "Support customers.",
            },
            {
                "code": "8111",
                "title": "Process operatives",
                "group": "8",
                "description": "Run production lines.",
            },
            {
                "code": "9111",
                "title": "Farm workers",
                "group": "9",
                "description": "Perform manual farm work.",
            },
        ],
    )
    _write_csv(
        data_dir / "crosswalk.csv",
        [
            "soc_code",
            "esco_uri",
            "relation_type",
            "confidence",
            "provenance",
            "reviewer_status",
        ],
        [
            {
                "soc_code": "2111",
                "esco_uri": "http://data.europa.eu/esco/skill/python",
                "relation_type": "related",
                "confidence": "0.72",
                "provenance": "llm-generated",
                "reviewer_status": "pending",
            },
            {
                "soc_code": "6111",
                "esco_uri": "http://data.europa.eu/esco/skill/patient-care",
                "relation_type": "exact",
                "confidence": "0.93",
                "provenance": "seed",
                "reviewer_status": "approved",
            },
            {
                "soc_code": "7111",
                "esco_uri": "http://data.europa.eu/esco/skill/power-bi",
                "relation_type": "close",
                "confidence": "0.88",
                "provenance": "llm-generated",
                "reviewer_status": "pending",
            },
        ],
    )
    return data_dir


def test_load_esco_index_from_csv(taxonomy_fixture_dir: Path) -> None:
    loader = TaxonomyLoader()

    esco_index = loader.load_esco_index(taxonomy_fixture_dir)

    assert len(esco_index.skills) == 3
    skill = esco_index.lookup_uri("http://data.europa.eu/esco/skill/power-bi")
    assert skill is not None
    assert skill.preferred_label == "Power BI"
    assert "Business intelligence" in skill.alt_labels


def test_esco_csv_preserves_json_labels_and_optional_fields(tmp_path: Path) -> None:
    csv_path = tmp_path / "esco_skills.csv"
    _write_csv(
        csv_path,
        ["uri", "preferred_label", "alt_labels", "category", "description"],
        [
            {
                "uri": "https://example.invalid/skill/1",
                "preferred_label": "Example skill",
                "alt_labels": '["label containing |", "second label"]',
                "category": "",
                "description": "",
            }
        ],
    )
    skill = load_esco_skills(csv_path)[0]
    assert skill.alt_labels == ["label containing |", "second label"]
    assert skill.category == skill.description == ""
    loaded = TaxonomyLoader().load_esco_index(tmp_path).lookup_uri(skill.uri)
    assert loaded == skill


def test_bundled_esco_snapshot_matches_official_records() -> None:
    backend_dir = Path(__file__).parents[2]
    source_csv = backend_dir / "data" / "taxonomy" / "esco_skills.csv"
    packaged_csv = backend_dir / "src" / "ats_checker" / "taxonomy" / "esco_skills.csv"
    assert source_csv.read_bytes() == packaged_csv.read_bytes()

    bundled = ESCOIndex()
    assert len(bundled.skills) == 13939
    python = bundled.lookup_uri(
        "http://data.europa.eu/esco/skill/ccd0a1d9-afda-43d9-b901-96344886e14d"
    )
    assert python is not None
    assert python.preferred_label == "Python (computer programming)"
    assert bundled.search("Python")[0] == python
    assert bundled.lookup_uri("http://data.europa.eu/esco/skill/python") is None
    assert SkillNormalizer(bundled).normalize("QuantumFluxCapacitorDesign").esco_uri is None


def test_load_soc_index_from_csv_has_all_major_groups(taxonomy_fixture_dir: Path) -> None:
    loader = TaxonomyLoader()

    soc_index = loader.load_soc_index(taxonomy_fixture_dir)

    assert len(soc_index.occupations) == 9
    assert {occupation.group for occupation in soc_index.occupations} == set("123456789")
    assert all(
        len(occupation.code) == 4 and occupation.code.isdigit()
        for occupation in soc_index.occupations
    )


def test_bundled_soc_2020_data_matches_packaged_ons_records() -> None:
    backend_dir = Path(__file__).parents[2]
    source_csv = backend_dir / "data" / "taxonomy" / "uk_soc_2020.csv"
    packaged_csv = backend_dir / "src" / "ats_checker" / "taxonomy" / "uk_soc_2020.csv"
    assert source_csv.read_bytes() == packaged_csv.read_bytes()

    bundled = UKSOCIndex()
    loaded = TaxonomyLoader().load_soc_index(source_csv.parent)
    assert bundled.occupations == loaded.occupations
    assert len(bundled.occupations) == 412
    assert {occupation.group for occupation in bundled.occupations} == set("123456789")
    assert len({occupation.code for occupation in bundled.occupations}) == 412

    software_roles = bundled.lookup("2134")
    assert software_roles is not None
    assert software_roles.title == "Programmers and software development professionals"
    quality_roles = bundled.lookup("2136")
    assert quality_roles is not None
    assert quality_roles.title == "IT quality and testing professionals"
    assert quality_roles.description.startswith(
        "IT quality and testing professionals test the quality of IT software"
    )
    carpenters = bundled.lookup("5316")
    assert carpenters is not None
    assert carpenters.title == "Carpenters and joiners"


def test_load_crosswalk_from_csv_filters_by_confidence(taxonomy_fixture_dir: Path) -> None:
    loader = TaxonomyLoader()

    crosswalk = loader.load_crosswalk(taxonomy_fixture_dir)

    high_confidence = crosswalk.get_mappings_by_confidence(0.9)
    assert len(high_confidence) == 1
    assert high_confidence[0].soc_code == "6111"


def test_loader_falls_back_to_bootstrap_when_files_missing(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    loader = TaxonomyLoader()

    with caplog.at_level("WARNING"):
        esco_index, soc_index, crosswalk = loader.load_all(tmp_path / "missing")

    assert isinstance(esco_index, ESCOIndex)
    assert isinstance(crosswalk, CrosswalkRepository)
    assert len(esco_index.skills) > 100
    assert len(soc_index.occupations) == 412
    assert len(crosswalk.mappings) > 10
    chief_executives = soc_index.lookup("1111")
    assert chief_executives is not None
    assert chief_executives.title == "Chief executives and senior officials"
    assert soc_index.lookup("1115") is None
    assert "using bootstrap data" in caplog.text.lower()


def test_loader_detects_duplicate_values(tmp_path: Path) -> None:
    data_dir = tmp_path / "taxonomy"
    data_dir.mkdir()

    _write_csv(
        data_dir / "esco_skills.csv",
        ["uri", "preferred_label", "alt_labels", "category", "description"],
        [
            {
                "uri": "http://data.europa.eu/esco/skill/shared",
                "preferred_label": "Skill A",
                "alt_labels": "",
                "category": "IT",
                "description": "Description A",
            },
            {
                "uri": "http://data.europa.eu/esco/skill/shared",
                "preferred_label": "Skill B",
                "alt_labels": "",
                "category": "IT",
                "description": "Description B",
            },
        ],
    )

    with pytest.raises(ValueError, match="Duplicate ESCO URI"):
        TaxonomyLoader().load_esco_index(data_dir)
