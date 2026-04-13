from __future__ import annotations

from types import MappingProxyType

from ats_checker.core.models import DEFAULT_UK_HEADING_SYNONYMS, MarketProfile, PhotoPolicy

GERMAN_HEADINGS: dict[str, list[str]] = {
    "experience": [
        "Berufserfahrung",
        "Arbeitserfahrung",
        "Berufliche Tätigkeit",
        "Beruflicher Werdegang",
    ],
    "education": [
        "Ausbildung",
        "Bildung",
        "Studium",
        "Akademische Ausbildung",
        "Schulbildung",
    ],
    "skills": [
        "Fähigkeiten",
        "Kenntnisse",
        "Kompetenzen",
        "Qualifikationen",
        "IT-Kenntnisse",
    ],
    "summary": ["Zusammenfassung", "Profil", "Über mich", "Kurzprofil"],
    "languages": ["Sprachen", "Sprachkenntnisse"],
    "certifications": ["Zertifikate", "Weiterbildung", "Fortbildung"],
    "contact": ["Kontakt", "Persönliche Daten", "Kontaktdaten"],
    "references": ["Referenzen"],
    "projects": ["Projekte"],
    "publications": ["Publikationen", "Veröffentlichungen"],
}

FRENCH_HEADINGS: dict[str, list[str]] = {
    "experience": ["Expérience professionnelle", "Expérience", "Parcours professionnel"],
    "education": ["Formation", "Études", "Parcours académique", "Diplômes"],
    "skills": ["Compétences", "Compétences techniques", "Savoir-faire"],
    "summary": ["Profil", "Résumé", "À propos", "Objectif professionnel"],
    "languages": ["Langues", "Compétences linguistiques"],
    "certifications": ["Certifications", "Diplômes complémentaires"],
    "contact": ["Coordonnées", "Informations personnelles"],
    "references": ["Références"],
    "projects": ["Projets"],
    "publications": ["Publications"],
}

DUTCH_HEADINGS: dict[str, list[str]] = {
    "experience": ["Werkervaring", "Arbeidsverleden", "Loopbaan"],
    "education": ["Opleiding", "Studie", "Opleidingen"],
    "skills": ["Vaardigheden", "Competenties", "Kennis"],
    "summary": ["Profiel", "Over mij", "Samenvatting"],
    "languages": ["Talen", "Taalvaardigheden"],
    "certifications": ["Certificaten", "Certificeringen"],
    "contact": ["Contactgegevens", "Persoonlijke gegevens"],
    "references": ["Referenties"],
    "projects": ["Projecten"],
    "publications": ["Publicaties"],
}

SPANISH_HEADINGS: dict[str, list[str]] = {
    "experience": ["Experiencia laboral", "Experiencia profesional", "Trayectoria"],
    "education": ["Formación", "Estudios", "Formación académica"],
    "skills": ["Habilidades", "Competencias", "Aptitudes"],
    "summary": ["Perfil", "Resumen", "Objetivo", "Sobre mí"],
    "languages": ["Idiomas"],
    "certifications": ["Certificaciones", "Cursos"],
    "contact": ["Datos personales", "Contacto"],
    "references": ["Referencias"],
    "projects": ["Proyectos"],
    "publications": ["Publicaciones"],
}

ITALIAN_HEADINGS: dict[str, list[str]] = {
    "experience": ["Esperienza lavorativa", "Esperienze professionali"],
    "education": ["Istruzione", "Formazione", "Studi"],
    "skills": ["Competenze", "Capacità", "Abilità"],
    "summary": ["Profilo", "Chi sono", "Obiettivo"],
    "languages": ["Lingue", "Conoscenze linguistiche"],
    "certifications": ["Certificazioni", "Attestati"],
    "contact": ["Dati personali", "Contatti"],
    "references": ["Referenze"],
    "projects": ["Progetti"],
    "publications": ["Pubblicazioni"],
}

POLISH_HEADINGS: dict[str, list[str]] = {
    "experience": ["Doświadczenie zawodowe", "Doświadczenie"],
    "education": ["Wykształcenie", "Edukacja"],
    "skills": ["Umiejętności", "Kompetencje"],
    "summary": ["Profil zawodowy", "O mnie", "Podsumowanie"],
    "languages": ["Języki obce", "Języki"],
    "certifications": ["Certyfikaty", "Szkolenia"],
    "contact": ["Dane osobowe", "Kontakt"],
    "references": ["Referencje"],
    "projects": ["Projekty"],
    "publications": ["Publikacje"],
}

EUROPASS_HEADINGS: dict[str, list[str]] = {
    "experience": ["Work experience", "Experiência profissional", "Experiencia laboral"],
    "education": ["Education and training", "Formación académica", "Istruzione e formazione"],
    "skills": [
        "Personal skills",
        "Communication skills",
        "Organisational / managerial skills",
        "Job-related skills",
        "Digital competence",
    ],
    "summary": ["Application for", "Personal statement", "Profile"],
    "languages": ["Mother tongue", "Other language(s)", "Language skills"],
    "certifications": ["Certifications", "Courses"],
    "contact": ["Personal information", "Contact details"],
    "references": ["References"],
    "projects": ["Projects"],
    "publications": ["Publications"],
}


def _copy_headings(source: dict[str, list[str]]) -> dict[str, list[str]]:
    return {key: list(values) for key, values in source.items()}


def _merge_heading_sets(*heading_sets: dict[str, list[str]]) -> dict[str, list[str]]:
    merged: dict[str, list[str]] = {}
    for heading_set in heading_sets:
        for canonical, values in heading_set.items():
            bucket = merged.setdefault(canonical, [])
            for value in values:
                if value not in bucket:
                    bucket.append(value)
    return merged


def _build_profiles() -> dict[str, MarketProfile]:
    return {
        "uk": MarketProfile(
            profile_id="uk",
            name="United Kingdom",
            max_pages=2,
            photo_policy=PhotoPolicy.DISCOURAGED,
            date_format="Month YYYY",
            languages=["en"],
            validation_rules={
                "preferred_page_range": [1, 2],
                "allow_personal_statement": True,
                "allow_key_skills": True,
                "warn_on_photo": True,
                "supports_right_to_work": True,
            },
            heading_synonyms=_copy_headings(DEFAULT_UK_HEADING_SYNONYMS),
        ),
        "dach-traditional": MarketProfile(
            profile_id="dach-traditional",
            name="DACH Traditional",
            max_pages=2,
            photo_policy=PhotoPolicy.COMMON,
            date_format="MM.YYYY",
            languages=["de"],
            validation_rules={
                "preferred_page_range": [1, 2],
                "allow_photo": True,
                "personal_data_tolerance": "high",
                "expects_localized_headings": True,
            },
            heading_synonyms=_merge_heading_sets(GERMAN_HEADINGS),
        ),
        "dach-international": MarketProfile(
            profile_id="dach-international",
            name="DACH International",
            max_pages=2,
            photo_policy=PhotoPolicy.OPTIONAL,
            date_format="MM/YYYY",
            languages=["de", "en"],
            validation_rules={
                "preferred_page_range": [1, 2],
                "allow_photo": True,
                "personal_data_tolerance": "medium",
                "accepts_english_sections": True,
            },
            heading_synonyms=_merge_heading_sets(DEFAULT_UK_HEADING_SYNONYMS, GERMAN_HEADINGS),
        ),
        "france": MarketProfile(
            profile_id="france",
            name="France",
            max_pages=2,
            photo_policy=PhotoPolicy.COMMON,
            date_format="MM/YYYY",
            languages=["fr"],
            validation_rules={
                "preferred_page_range": [1, 2],
                "allow_photo": True,
                "personal_data_tolerance": "high",
                "prefers_concise_cv": True,
            },
            heading_synonyms=_merge_heading_sets(FRENCH_HEADINGS),
        ),
        "netherlands": MarketProfile(
            profile_id="netherlands",
            name="Netherlands",
            max_pages=2,
            photo_policy=PhotoPolicy.DISCOURAGED,
            date_format="MM-YYYY",
            languages=["nl"],
            validation_rules={
                "preferred_page_range": [1, 2],
                "warn_on_photo": True,
                "personal_data_tolerance": "medium",
                "accepts_concise_contact_block": True,
            },
            heading_synonyms=_merge_heading_sets(DUTCH_HEADINGS),
        ),
        "nordics": MarketProfile(
            profile_id="nordics",
            name="Nordic Countries",
            max_pages=2,
            photo_policy=PhotoPolicy.DISCOURAGED,
            date_format="YYYY-MM",
            languages=["en", "sv", "da", "no", "nb", "nn", "fi", "is"],
            validation_rules={
                "preferred_page_range": [1, 2],
                "warn_on_photo": True,
                "personal_data_tolerance": "low",
                "accepts_english_sections": True,
            },
            heading_synonyms=_merge_heading_sets(DEFAULT_UK_HEADING_SYNONYMS),
        ),
        "southern-europe": MarketProfile(
            profile_id="southern-europe",
            name="Southern Europe",
            max_pages=2,
            photo_policy=PhotoPolicy.COMMON,
            date_format="MM/YYYY",
            languages=["es", "it"],
            validation_rules={
                "preferred_page_range": [1, 2],
                "allow_photo": True,
                "personal_data_tolerance": "high",
                "cefr_expected": True,
            },
            heading_synonyms=_merge_heading_sets(SPANISH_HEADINGS, ITALIAN_HEADINGS),
        ),
        "cee": MarketProfile(
            profile_id="cee",
            name="Central & Eastern Europe",
            max_pages=2,
            photo_policy=PhotoPolicy.OPTIONAL,
            date_format="DD.MM.YYYY",
            languages=["pl", "cs", "sk", "hu", "ro", "bg", "hr", "sl", "lt", "lv", "et"],
            validation_rules={
                "preferred_page_range": [1, 2],
                "allow_photo": True,
                "personal_data_tolerance": "medium",
                "cefr_expected": True,
            },
            heading_synonyms=_merge_heading_sets(POLISH_HEADINGS),
        ),
        "europass": MarketProfile(
            profile_id="europass",
            name="Pan-European / Europass",
            max_pages=4,
            photo_policy=PhotoPolicy.OPTIONAL,
            date_format="DD/MM/YYYY",
            languages=["en", "de", "fr", "nl", "es", "it", "pl", "pt"],
            validation_rules={
                "preferred_page_range": [2, 4],
                "allow_photo": True,
                "personal_data_tolerance": "medium",
                "europass_format": True,
                "cefr_expected": True,
            },
            heading_synonyms=_merge_heading_sets(DEFAULT_UK_HEADING_SYNONYMS, EUROPASS_HEADINGS),
        ),
    }


_PROFILES = _build_profiles()
_PROFILE_BY_LANGUAGE = {
    "en": "uk",
    "de": "dach-traditional",
    "fr": "france",
    "nl": "netherlands",
    "sv": "nordics",
    "da": "nordics",
    "no": "nordics",
    "nb": "nordics",
    "nn": "nordics",
    "fi": "nordics",
    "is": "nordics",
    "es": "southern-europe",
    "it": "southern-europe",
    "pl": "cee",
    "cs": "cee",
    "sk": "cee",
    "hu": "cee",
    "ro": "cee",
    "bg": "cee",
    "hr": "cee",
    "sl": "cee",
    "lt": "cee",
    "lv": "cee",
    "et": "cee",
}


class MarketProfileRegistry:
    """Lookup registry for UK and European market-specific CV validation profiles."""

    _profiles = MappingProxyType(_PROFILES)

    @classmethod
    def get(cls, profile_id: str) -> MarketProfile:
        normalized = profile_id.strip().lower()
        try:
            return cls._profiles[normalized].model_copy(deep=True)
        except KeyError as exc:
            raise ValueError(f"Unknown market profile '{profile_id}'.") from exc

    @classmethod
    def list_profiles(cls) -> list[MarketProfile]:
        return [profile.model_copy(deep=True) for profile in cls._profiles.values()]

    @classmethod
    def get_by_language(cls, language_code: str) -> MarketProfile | None:
        normalized = language_code.strip().lower()
        profile_id = _PROFILE_BY_LANGUAGE.get(normalized)
        if profile_id is None:
            return None
        return cls.get(profile_id)
