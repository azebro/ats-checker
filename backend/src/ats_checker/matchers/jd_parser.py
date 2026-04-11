from __future__ import annotations

import re

from ats_checker.core.models import ParsedJD, Preferences, Requirements

_REQUIRED_HEADINGS = (
    "required",
    "requirements",
    "must have",
    "essential",
    "qualifications",
)
_PREFERRED_HEADINGS = ("preferred", "nice to have", "desirable", "bonus")
_RESPONSIBILITY_HEADINGS = ("responsibilities", "what you'll do", "role overview")
_EXPERIENCE_PATTERNS = (
    re.compile(
        r"(?i)\b(?:minimum|min\.?|at least|around|approximately)\s*(\d+)\+?\s+years?"
        r"(?:\s+of)?\s+experience"
    ),
    re.compile(r"(?i)\b(\d+)\+?\s+years?(?:\s+of)?\s+experience"),
    re.compile(r"(?i)\b(\d+)\+?\s+years?\b"),
)
_SKILL_CUE_RE = re.compile(
    r"(?i)\b(?:experience with|proficiency in|knowledge of|expertise in|skills? in|"
    r"hands[- ]on(?: experience)? with|working knowledge of|familiarity with)\s+"
    r"([A-Za-z0-9+#/().,&\-\s]{2,100})"
)
_MONTH_NAME_RE = re.compile(
    r"(?i)\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|"
    r"dec(?:ember)?)\b"
)


class BasicJDParser:
    """Deterministic Phase 1 job-description parser."""

    def parse(self, text: str) -> ParsedJD:
        cleaned_text = text.strip()
        lines = [line.strip() for line in cleaned_text.splitlines() if line.strip()]
        title = lines[0] if lines else "Job Description"
        sections = self._collect_sections(cleaned_text)

        required_skills = self._extract_skills(sections["required"])
        preferred_skills = self._extract_skills(sections["preferred"])
        if not required_skills and not preferred_skills:
            required_skills = self._extract_fallback_skills(cleaned_text)

        required_education, preferred_education = self._extract_education_levels(cleaned_text)

        return ParsedJD(
            title=title,
            required=Requirements(
                skills=required_skills,
                education_level=required_education,
                experience_years=self._extract_experience_years(cleaned_text),
            ),
            preferred=Preferences(
                skills=preferred_skills,
                education_level=preferred_education,
                nice_to_have=list(preferred_skills),
            ),
            responsibilities=self._extract_responsibilities(sections["responsibilities"]),
        )

    def _collect_sections(self, text: str) -> dict[str, list[str]]:
        sections: dict[str, list[str]] = {
            "required": [],
            "preferred": [],
            "responsibilities": [],
        }
        current: str | None = None

        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                current = None
                continue

            section_name, payload = self._match_heading(line)
            if section_name is not None:
                current = section_name
                if payload:
                    sections[section_name].append(payload)
                continue

            if current is not None:
                sections[current].append(line)

        return sections

    def _match_heading(self, line: str) -> tuple[str | None, str]:
        for section_name, headings in (
            ("required", _REQUIRED_HEADINGS),
            ("preferred", _PREFERRED_HEADINGS),
            ("responsibilities", _RESPONSIBILITY_HEADINGS),
        ):
            for heading in headings:
                pattern = re.compile(rf"(?i)^{re.escape(heading)}\s*:?\s*(.*)$")
                match = pattern.match(line)
                if match:
                    return section_name, match.group(1).strip()
        return None, ""

    def _extract_skills(self, lines: list[str]) -> list[str]:
        skills: list[str] = []
        for line in lines:
            skills.extend(self._split_skill_candidates(line))
        return self._dedupe_preserve_order(skills)

    def _extract_fallback_skills(self, text: str) -> list[str]:
        skills: list[str] = []
        for match in _SKILL_CUE_RE.finditer(text):
            skills.extend(self._split_skill_candidates(match.group(1)))

        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line or len(line) > 100:
                continue
            if line.startswith(("•", "-", "*")):
                skills.extend(self._split_skill_candidates(line))

        return self._dedupe_preserve_order(skills)

    def _split_skill_candidates(self, value: str) -> list[str]:
        trimmed = value.strip()
        if not trimmed:
            return []

        payload = re.sub(
            r"(?i)^(?:required|requirements|must have|essential|preferred|nice to have|"
            r"desirable|qualifications)\s*:?\s*",
            "",
            trimmed,
        )
        payload = re.sub(
            r"(?i)\b(?:experience with|proficiency in|knowledge of|expertise in|skills? in|"
            r"hands[- ]on(?: experience)? with|working knowledge of|familiarity with)\b",
            "",
            payload,
        )
        payload = payload.replace("•", ",").replace("|", ",")

        items: list[str] = []
        for part in re.split(r"[,;\n]", payload):
            for token in re.split(r"(?i)\b(?:and|or)\b", part):
                cleaned = self._clean_skill_token(token)
                if cleaned:
                    items.append(cleaned)
        return items

    def _clean_skill_token(self, token: str) -> str | None:
        cleaned = token.strip(" -*•.\t")
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if not cleaned:
            return None

        lowered = cleaned.lower()
        if any(marker in lowered for marker in ("year", "degree", "qualification", "salary")):
            return None
        if len(cleaned) < 2 or len(cleaned) > 40:
            return None
        if len(cleaned.split()) > 5 and _MONTH_NAME_RE.search(cleaned):
            return None
        return cleaned

    def _extract_experience_years(self, text: str) -> int | None:
        for pattern in _EXPERIENCE_PATTERNS:
            match = pattern.search(text)
            if match:
                return int(match.group(1))
        return None

    def _extract_education_levels(self, text: str) -> tuple[str | None, str | None]:
        required_level: str | None = None
        preferred_level: str | None = None

        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            degree = self._match_degree(line)
            if degree is None:
                continue

            lowered = line.lower()
            if any(marker in lowered for marker in _PREFERRED_HEADINGS):
                preferred_level = preferred_level or degree
            elif any(marker in lowered for marker in _REQUIRED_HEADINGS) or "required" in lowered:
                required_level = required_level or degree
            else:
                required_level = required_level or degree

        return required_level, preferred_level

    @staticmethod
    def _match_degree(line: str) -> str | None:
        patterns = (
            (r"(?i)\b(phd|doctorate|dphil)\b", "PhD"),
            (r"(?i)\b(master'?s|msc|m\.sc|ma)\b", "Master's degree"),
            (r"(?i)\b(bachelor'?s|bsc|b\.sc|ba)\b", "Bachelor's degree"),
            (r"(?i)\b(hnd|hnc|nvq|rqf|a-?levels?|gcses?)\b", "Further education qualification"),
        )
        for pattern, label in patterns:
            if re.search(pattern, line):
                return label
        return None

    @staticmethod
    def _extract_responsibilities(lines: list[str]) -> list[str]:
        cleaned = [line.strip(" -*•") for line in lines if line.strip(" -*•")]
        return cleaned[:8]

    @staticmethod
    def _dedupe_preserve_order(values: list[str]) -> list[str]:
        seen: set[str] = set()
        deduped: list[str] = []
        for value in values:
            key = re.sub(r"[^a-z0-9+#./]+", " ", value.lower()).strip()
            if not key or key in seen:
                continue
            seen.add(key)
            deduped.append(value)
        return deduped
