from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from ats_checker.taxonomy.esco_index import ESCOIndex, ESCOSkill


@pytest.fixture(scope="session")
def synthetic_esco_index() -> ESCOIndex:
    def skill(name: str, slug: str, alternatives: list[str], category: str = "IT") -> ESCOSkill:
        return ESCOSkill(
            uri=f"http://data.europa.eu/esco/skill/{slug}",
            preferred_label=name,
            alt_labels=alternatives,
            category=category,
        )

    return ESCOIndex(
        [
            skill("Python", "python", ["Python programming", "Python 3"]),
            skill("JavaScript", "javascript", ["JS", "ECMAScript"]),
            skill("Kubernetes", "kubernetes", ["K8s", "container orchestration"]),
            skill("Docker", "docker", ["Docker containers", "containerisation"]),
            skill("SQL", "sql", ["Structured Query Language"]),
            skill("Agile methodology", "agile", ["Scrum"]),
            skill("project management", "project-management", ["project planning"], "Business"),
            skill("data analytics", "data-analytics", ["data analysis"], "Business"),
        ]
    )


def _resolve_fixture_path(root: Path, name: str) -> Path:
    candidate = root / name
    if candidate.exists():
        return candidate

    matches = sorted(root.rglob(name))
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise FileNotFoundError(f"Fixture '{name}' was not found under {root}.")
    raise ValueError(f"Fixture name '{name}' is ambiguous under {root}: {matches}")


@pytest.fixture(scope="session")
def fixtures_dir() -> Path:
    return Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def cv_fixtures_dir(fixtures_dir: Path) -> Path:
    return fixtures_dir / "cvs"


@pytest.fixture(scope="session")
def jd_fixtures_dir(fixtures_dir: Path) -> Path:
    return fixtures_dir / "jds"


@pytest.fixture(scope="session")
def expected_dir(fixtures_dir: Path) -> Path:
    return fixtures_dir / "expected"


@pytest.fixture(scope="session")
def load_fixture(fixtures_dir: Path) -> Callable[[str], str]:
    def _load(name: str) -> str:
        path = _resolve_fixture_path(fixtures_dir, name)
        return path.read_text(encoding="utf-8")

    return _load


@pytest.fixture(scope="session")
def load_expected(expected_dir: Path) -> Callable[[str], dict[str, object]]:
    def _load(name: str) -> dict[str, object]:
        path = _resolve_fixture_path(expected_dir, name)
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)

    return _load
