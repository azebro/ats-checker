from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from ats_checker.api.app import app
from ats_checker.core.language_detector import LanguageDetector
from ats_checker.core.market_profiles import MarketProfileRegistry
from ats_checker.core.models import FileInput, PhotoPolicy
from ats_checker.extractors.section_detector import SectionDetector
from ats_checker.parsers.europass_detector import EuropassDetector
from ats_checker.pipeline.jobs import JobManager
from ats_checker.pipeline.orchestrator import PipelineOrchestrator

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("profile_id", "expected_pages", "expected_photo_policy", "heading", "canonical_name"),
    [
        ("uk", 2, PhotoPolicy.DISCOURAGED, "Personal Statement", "summary"),
        ("dach-traditional", 2, PhotoPolicy.COMMON, "Berufserfahrung", "experience"),
        ("dach-international", 2, PhotoPolicy.OPTIONAL, "Kurzprofil", "summary"),
        ("france", 2, PhotoPolicy.COMMON, "Formation", "education"),
        ("netherlands", 2, PhotoPolicy.DISCOURAGED, "Werkervaring", "experience"),
        ("nordics", 2, PhotoPolicy.DISCOURAGED, "Key Skills", "skills"),
        ("southern-europe", 2, PhotoPolicy.COMMON, "Competenze", "skills"),
        ("cee", 2, PhotoPolicy.OPTIONAL, "Doświadczenie zawodowe", "experience"),
        ("europass", 4, PhotoPolicy.OPTIONAL, "Digital competence", "skills"),
    ],
)
def test_market_profile_rules_and_heading_recognition(
    profile_id: str,
    expected_pages: int,
    expected_photo_policy: PhotoPolicy,
    heading: str,
    canonical_name: str,
) -> None:
    profile = MarketProfileRegistry.get(profile_id)

    assert profile.max_pages == expected_pages
    assert profile.photo_policy is expected_photo_policy

    detector = SectionDetector(heading_map=profile.heading_synonyms)
    sections = detector.detect_sections(f"{heading}\nExample content")

    assert [section.canonical_name for section in sections] == [canonical_name]


def test_market_profile_registry_lookup_listing_and_language_selection() -> None:
    profiles = MarketProfileRegistry.list_profiles()
    profile_ids = {profile.profile_id for profile in profiles}

    assert len(profiles) >= 9
    assert {"uk", "france", "cee", "europass"}.issubset(profile_ids)
    assert MarketProfileRegistry.get_by_language("de").profile_id == "dach-traditional"
    assert MarketProfileRegistry.get_by_language("nl").profile_id == "netherlands"
    assert MarketProfileRegistry.get_by_language("pl").profile_id == "cee"
    assert MarketProfileRegistry.get_by_language("xx") is None


@pytest.mark.parametrize(
    ("text", "expected_language"),
    [
        (
            "Experienced project manager with ten years of delivery leadership across finance, "
            "operations, and stakeholder communication. Skilled in planning, reporting, and risk "
            "management for cross-functional teams.",
            "en",
        ),
        (
            "Erfahrene Projektmanagerin mit mehr als zehn Jahren Berufserfahrung in "
            "Programmsteuerung, Stakeholder-Management und Prozessoptimierung in internationalen "
            "Unternehmen.",
            "de",
        ),
        (
            "Chef de projet expérimenté avec plus de huit ans d'expérience en coordination, "
            "communication avec les parties prenantes et amélioration continue des processus.",
            "fr",
        ),
        (
            "Ervaren projectmanager met ruime ervaring in stakeholdermanagement, planning, "
            "rapportage en het begeleiden van multidisciplinaire teams binnen internationale "
            "organisaties.",
            "nl",
        ),
        (
            "Profesional con amplia experiencia en gestión de proyectos, coordinación de equipos y "
            "mejora de procesos, con foco en comunicación y entrega de resultados.",
            "es",
        ),
        (
            "Professionista con esperienza pluriennale nella gestione di progetti, "
            "nel coordinamento "
            "dei team e nel miglioramento dei processi in contesti internazionali.",
            "it",
        ),
        (
            "Doświadczona kierowniczka projektów z wieloletnią praktyką w zarządzaniu zespołami, "
            "komunikacji z interesariuszami oraz usprawnianiu procesów operacyjnych.",
            "pl",
        ),
    ],
)
def test_language_detection_returns_expected_iso_code(text: str, expected_language: str) -> None:
    detector = LanguageDetector()
    language_code, confidence = detector.detect_with_confidence(text)

    assert language_code == expected_language
    assert confidence > 0.5


@pytest.mark.parametrize(
    ("text", "expected_level"),
    [
        ("A1", "A1"),
        ("A2 - elementary", "A2"),
        ("Upper Intermediate (B2)", "B2"),
        ("CEFR B1", "B1"),
        ("Professional working proficiency C1", "C1"),
        ("Native-like proficiency: C2", "C2"),
        ("No CEFR level stated", None),
    ],
)
def test_parse_cefr_level(text: str, expected_level: str | None) -> None:
    assert LanguageDetector.parse_cefr_level(text) == expected_level


def test_europass_detection_and_section_discovery() -> None:
    detector = EuropassDetector()
    text = (
        "Europass\n"
        "PERSONAL INFORMATION\n"
        "WORK EXPERIENCE\n"
        "EDUCATION AND TRAINING\n"
        "PERSONAL SKILLS\n"
        "MOTHER TONGUE\n"
        "OTHER LANGUAGE(S)\n"
        "Understanding Speaking Writing\n"
        "Digital competence\n"
    )

    assert detector.is_europass(text, {"source": "europass-template.pdf"}) is True
    assert detector.detect_europass_sections(text) == [
        "PERSONAL INFORMATION",
        "WORK EXPERIENCE",
        "EDUCATION AND TRAINING",
        "PERSONAL SKILLS",
        "MOTHER TONGUE",
        "OTHER LANGUAGE(S)",
        "Digital competence",
    ]


def test_profiles_endpoint_lists_available_profiles() -> None:
    client = TestClient(app)

    response = client.get("/api/v1/profiles")

    assert response.status_code == 200
    payload = response.json()
    profile_ids = {profile["profile_id"] for profile in payload["profiles"]}
    assert {"uk", "dach-traditional", "europass"}.issubset(profile_ids)


def test_orchestrator_autoselects_profile_from_detected_cv_language() -> None:
    job_manager = JobManager()
    orchestrator = PipelineOrchestrator(job_manager)
    german_cv = (
        "Berufserfahrung\n"
        "Projektmanagerin bei Beispiel GmbH\n"
        "Leitung internationaler Programme, Koordination von Stakeholdern und Optimierung "
        "betrieblicher Prozesse.\n"
        "Ausbildung\n"
        "Master of Science in Wirtschaftsinformatik\n"
        "Fähigkeiten\n"
        "Projektmanagement, Kommunikation, Prozessverbesserung\n"
    ).encode()
    file_input = FileInput(
        content=german_cv,
        filename="kandidat.txt",
        content_type="text/plain",
    )
    job = job_manager.create_job(file_input)

    orchestrator.run(
        job.job_id,
        german_cv,
        "kandidat.txt",
        market_profile="uk",
        market_profile_explicit=False,
        content_type="text/plain",
    )

    completed_job = job_manager.get_job(job.job_id)
    assert completed_job is not None
    assert completed_job.market_profile.profile_id == "dach-traditional"
