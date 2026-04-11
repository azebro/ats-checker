from __future__ import annotations

import re

from ats_checker.core.models import Certification, EducationEntry

DEGREE_LEVELS = {
    1: ["gcse", "o level", "cse"],
    2: ["a level", "as level", "btec", "hnc", "hnd", "nvq", "foundation degree", "access"],
    3: ["bsc", "ba", "beng", "llb", "bsc hons", "ba hons", "bachelor"],
    4: ["msc", "ma", "mba", "meng", "mphil", "pgdip", "pgce", "master"],
    5: ["phd", "dphil", "doctorate", "dba"],
}
_DEGREE_KEYWORDS = sorted(
    {keyword for values in DEGREE_LEVELS.values() for keyword in values}
    | {
        "city & guilds",
        "city and guilds",
        "apprenticeship",
        "apprenticeships",
        "a-level",
        "a-levels",
        "as-level",
        "as-levels",
        "gcses",
    },
    key=len,
    reverse=True,
)
_DEGREE_RE = re.compile(
    rf"\b({'|'.join(re.escape(keyword) for keyword in _DEGREE_KEYWORDS)})\b",
    re.IGNORECASE,
)
_HONOURS_RE = re.compile(r"\((?:hons|honours)\)", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_INSTITUTION_HINTS = (
    "university",
    "college",
    "school",
    "institute",
    "academy",
    "polytechnic",
)
_CERTIFICATION_KEYWORDS = (
    "mrics",
    "frics",
    "acca",
    "cipd",
    "ceng",
    "prince2",
    "pmp",
    "cima",
    "aca",
    "aat",
)


class EducationExtractor:
    """Extract education entries and UK professional certifications from CV text."""

    def extract(self, text: str) -> list[EducationEntry]:
        entries: list[EducationEntry] = []
        seen: set[tuple[str | None, str | None, str | None, str | None]] = set()
        for line in self._candidate_lines(text):
            if (
                any(keyword in line.lower() for keyword in _CERTIFICATION_KEYWORDS)
                and not _DEGREE_RE.search(line)
            ):
                continue
            entry = self._parse_line(line)
            if entry is None:
                continue
            key = (
                entry.degree_type.lower() if entry.degree_type else None,
                entry.field.lower() if entry.field else None,
                entry.institution.lower() if entry.institution else None,
                str(entry.graduation_date) if entry.graduation_date else None,
            )
            if key not in seen:
                seen.add(key)
                entries.append(entry)
        return entries

    def extract_certifications(self, text: str) -> list[Certification]:
        certifications: list[Certification] = []
        seen: set[str] = set()
        for line in self._candidate_lines(text):
            lowered = line.lower()
            if not any(keyword in lowered for keyword in _CERTIFICATION_KEYWORDS):
                continue
            name = re.sub(r"^[•\-\s]+", "", line).strip()
            key = name.lower()
            if key in seen:
                continue
            seen.add(key)
            certifications.append(Certification(name=name))
        return certifications

    def _parse_line(self, line: str) -> EducationEntry | None:
        match = _DEGREE_RE.search(line)
        if not match:
            return None

        degree_text = match.group(0).strip()
        if honours_match := _HONOURS_RE.search(line):
            degree_text = f"{degree_text} {honours_match.group(0)}"

        graduation_date = _YEAR_RE.search(line)
        line_without_year = _YEAR_RE.sub("", line).strip(" ,;-")
        trailing = line_without_year[match.end() :].strip(" ,:-")
        if trailing.lower().startswith("in "):
            trailing = trailing[3:].strip()

        parts = [part.strip(" -•") for part in re.split(r",|;|[–—]", trailing) if part.strip(" -•")]
        field: str | None = None
        institution: str | None = None
        for part in parts:
            lowered = part.lower()
            if institution is None and any(hint in lowered for hint in _INSTITUTION_HINTS):
                institution = part
                continue
            if field is None and not _YEAR_RE.search(part):
                field = part

        if field is None and ":" in line_without_year:
            _, _, tail = line_without_year.partition(":")
            field = tail.strip() or None

        return EducationEntry(
            degree_type=self._normalise_degree_type(degree_text),
            field=field,
            institution=institution,
            graduation_date=graduation_date.group(0) if graduation_date else None,
        )

    @staticmethod
    def _candidate_lines(text: str) -> list[str]:
        return [line.strip() for line in text.splitlines() if line.strip()]

    @staticmethod
    def _normalise_degree_type(value: str) -> str:
        cleaned = re.sub(r"\s+", " ", value).strip()
        replacements = {
            "bsc": "BSc",
            "ba": "BA",
            "beng": "BEng",
            "llb": "LLB",
            "msc": "MSc",
            "ma": "MA",
            "mba": "MBA",
            "meng": "MEng",
            "mphil": "MPhil",
            "pgdip": "PGDip",
            "pgce": "PGCE",
            "phd": "PhD",
            "dphil": "DPhil",
            "dba": "DBA",
            "hnc": "HNC",
            "hnd": "HND",
            "gcse": "GCSE",
            "gcses": "GCSEs",
            "a level": "A-Level",
            "a-level": "A-Level",
            "a-levels": "A-Levels",
            "as level": "AS Level",
            "as-level": "AS Level",
        }
        lower = cleaned.lower()
        for source, target in replacements.items():
            if lower.startswith(source):
                suffix = cleaned[len(source) :]
                return f"{target}{suffix}"
        return cleaned
