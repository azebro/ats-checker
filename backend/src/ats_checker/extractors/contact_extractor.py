from __future__ import annotations

import re
from collections.abc import Iterable

from ats_checker.core.models import ContactInfo

EMAIL_PATTERN = r"[\w\.\-\+]+@[\w\.\-]+\.\w{2,}"
UK_PHONE = r"(?:\+?44[\s\-\.]?|0)\d{2,4}[\s\-\.]?\d{3,4}[\s\-\.]?\d{3,4}"
UK_MOBILE = r"(?:\+?44[\s\-\.]?7|07)\d{3}[\s\-\.]?\d{6}"
PHONE_INTL = (
    r"\+?\d{1,3}[\s\-\.]?\(?\d{1,4}\)?[\s\-\.]?\d{2,4}[\s\-\.]?\d{2,4}"
    r"(?:[\s\-\.]?\d{2,4})?"
)
LINKEDIN = r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w\-]+"
GITHUB = r"(?:https?://)?(?:www\.)?github\.com/[\w\-]+"

EMAIL_RE = re.compile(EMAIL_PATTERN, re.IGNORECASE)
UK_MOBILE_RE = re.compile(UK_MOBILE, re.IGNORECASE)
UK_PHONE_RE = re.compile(UK_PHONE, re.IGNORECASE)
PHONE_INTL_RE = re.compile(PHONE_INTL, re.IGNORECASE)
LINKEDIN_RE = re.compile(LINKEDIN, re.IGNORECASE)
GITHUB_RE = re.compile(GITHUB, re.IGNORECASE)

_URL_PREFIX_RE = re.compile(r"^https?://", re.IGNORECASE)
_SPECIAL_CHAR_RE = re.compile(r"[^A-Za-z'\-\s]")


class ContactExtractor:
    """Extract contact details from the top of a CV using UK-aware heuristics."""

    def extract(self, text: str) -> ContactInfo:
        lines = [self._clean_value(line) for line in text.splitlines() if line.strip()]
        email = self._first_match(EMAIL_RE, text)
        phone = self._first_phone(text)
        linkedin = self._normalise_url(self._first_match(LINKEDIN_RE, text))
        github = self._normalise_url(self._first_match(GITHUB_RE, text))
        name = self._extract_name(lines[:10], email)
        location = self._extract_location(lines[:10], name, email, phone, linkedin, github)
        return ContactInfo(
            name=name,
            email=email,
            phone=phone,
            location=location,
            linkedin=linkedin,
            github=github,
        )

    @staticmethod
    def _first_match(pattern: re.Pattern[str], text: str) -> str | None:
        match = pattern.search(text)
        return ContactExtractor._clean_value(match.group(0)) if match else None

    @staticmethod
    def _clean_value(value: str) -> str:
        return re.sub(r"\s+", " ", value).strip(" \t,;|")

    def _first_phone(self, text: str) -> str | None:
        for pattern in (UK_MOBILE_RE, UK_PHONE_RE, PHONE_INTL_RE):
            match = pattern.search(text)
            if match:
                return self._clean_value(match.group(0))
        return None

    def _extract_name(self, lines: list[str], email: str | None) -> str | None:
        candidates = [line for line in lines if self._looks_like_name(line)]
        if not candidates:
            return None

        if email:
            email_tokens = {
                token.lower()
                for token in re.split(r"[._+\-]+", email.split("@", maxsplit=1)[0])
                if token
            }
            scored = sorted(
                candidates,
                key=lambda candidate: (
                    self._email_overlap_score(candidate, email_tokens),
                    -lines.index(candidate),
                ),
                reverse=True,
            )
            if scored and self._email_overlap_score(scored[0], email_tokens) > 0:
                return scored[0]
        return candidates[0]

    def _extract_location(
        self,
        lines: list[str],
        name: str | None,
        email: str | None,
        phone: str | None,
        linkedin: str | None,
        github: str | None,
    ) -> str | None:
        excluded = {value for value in (name, email, phone, linkedin, github) if value}
        for line in lines[1:6]:
            lowered = line.lower()
            if (
                line in excluded
                or "@" in line
                or "linkedin.com" in lowered
                or "github.com" in lowered
            ):
                continue
            if any(char.isdigit() for char in line):
                continue
            if 1 <= len(line.split()) <= 5:
                return line
        return None

    def _looks_like_name(self, line: str) -> bool:
        if _SPECIAL_CHAR_RE.search(line):
            return False
        words = [word for word in line.split() if word]
        if not 2 <= len(words) <= 4:
            return False
        return all(self._is_title_word(word) for word in words)

    @staticmethod
    def _is_title_word(word: str) -> bool:
        parts = [part for part in re.split(r"[-']", word) if part]
        return bool(parts) and all(part[0].isupper() and part[1:].islower() for part in parts)

    @staticmethod
    def _email_overlap_score(candidate: str, email_tokens: Iterable[str]) -> int:
        name_tokens = {token.lower() for token in candidate.split()}
        return len(name_tokens.intersection(email_tokens))

    @staticmethod
    def _normalise_url(value: str | None) -> str | None:
        if value is None:
            return None
        return value if _URL_PREFIX_RE.match(value) else f"https://{value}"
