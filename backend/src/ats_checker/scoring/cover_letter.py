from __future__ import annotations

import re
from dataclasses import dataclass, field

from ats_checker.core.models import CandidateRecord, ParsedJD


@dataclass
class CoverLetterCheck:
    """A single binary check on a cover letter."""

    name: str
    passed: bool
    message: str


@dataclass
class CoverLetterScore:
    """Cover letter validation result."""

    parseability: float = 0.0  # 0-10: can ATS extract text?
    content_relevance: float = 0.0  # 0-10: how relevant to JD?
    structure: float = 0.0  # 0-5: proper letter structure?
    consistency: float = 0.0  # 0-5: consistent with CV?
    total: float = 0.0  # 0-30 composite
    binary_checks: list[CoverLetterCheck] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)


_GREETING_PATTERNS = re.compile(
    r"^\s*(dear|to whom it may concern|hi[, ]|hello[, ]|good (morning|afternoon|evening))",
    re.IGNORECASE,
)

_CLOSING_PATTERNS = re.compile(
    r"(sincerely|kind regards|best regards|yours faithfully|yours sincerely"
    r"|regards|respectfully|with best regards|many thanks|warm regards)",
    re.IGNORECASE,
)

_CASUAL_INDICATORS = re.compile(
    r"\b(lol|gonna|wanna|dunno|tbh|omg|lmao|btw|ngl|imo|imo|bro|dude"
    r"|hey dude|cheers mate|innit|fyi)\b",
    re.IGNORECASE,
)

_HIDDEN_TEXT_PATTERN = re.compile(r"(\S)\1{20,}")


class CoverLetterValidator:
    """Validates cover letters for ATS compatibility and quality."""

    def validate(
        self,
        cover_letter_text: str,
        candidate: CandidateRecord | None = None,
        parsed_jd: ParsedJD | None = None,
    ) -> CoverLetterScore:
        """Validate a cover letter for ATS compatibility."""
        checks: list[CoverLetterCheck] = []
        recommendations: list[str] = []

        parseability, parse_checks = self._check_parseability(cover_letter_text)
        checks.extend(parse_checks)

        structure, struct_checks = self._check_structure(cover_letter_text)
        checks.extend(struct_checks)

        content_relevance = 0.0
        if parsed_jd is not None:
            content_relevance, rel_checks = self._check_content_relevance(
                cover_letter_text, parsed_jd
            )
            checks.extend(rel_checks)

        consistency = 0.0
        if candidate is not None:
            consistency, cons_checks = self._check_consistency(cover_letter_text, candidate)
            checks.extend(cons_checks)

        total = parseability + content_relevance + structure + consistency

        # Build recommendations from failed checks
        for check in checks:
            if not check.passed:
                recommendations.append(check.message)

        return CoverLetterScore(
            parseability=parseability,
            content_relevance=content_relevance,
            structure=structure,
            consistency=consistency,
            total=round(total, 1),
            binary_checks=checks,
            recommendations=recommendations,
        )

    def _check_parseability(
        self, text: str
    ) -> tuple[float, list[CoverLetterCheck]]:
        checks: list[CoverLetterCheck] = []
        score = 0.0

        # Text extractable
        is_extractable = len(text.strip()) > 10
        checks.append(
            CoverLetterCheck(
                name="text_extractable",
                passed=is_extractable,
                message=(
                    "Text extracted successfully."
                    if is_extractable
                    else "No extractable text found in the cover letter."
                ),
            )
        )
        if is_extractable:
            score += 3.0

        # Word count
        words = text.split()
        word_count = len(words)
        reasonable = 200 <= word_count <= 800
        checks.append(
            CoverLetterCheck(
                name="reasonable_length",
                passed=reasonable,
                message=(
                    f"Word count ({word_count}) is within the ideal range."
                    if reasonable
                    else f"Word count ({word_count}) is outside the 200-800 word range."
                ),
            )
        )
        if reasonable:
            score += 3.0
        elif word_count > 0:
            # Partial credit for being close
            if 100 <= word_count < 200 or 800 < word_count <= 1000:
                score += 1.5

        # No hidden text / keyword stuffing
        has_hidden = bool(_HIDDEN_TEXT_PATTERN.search(text))
        checks.append(
            CoverLetterCheck(
                name="no_hidden_text",
                passed=not has_hidden,
                message=(
                    "No hidden text or keyword stuffing detected."
                    if not has_hidden
                    else "Possible keyword stuffing detected — remove hidden or repeated text."
                ),
            )
        )
        if not has_hidden and is_extractable:
            score += 2.0

        # Clean formatting (no excessive whitespace / special chars)
        excessive_whitespace = len(re.findall(r"\n{4,}", text)) > 2
        excessive_special = len(re.findall(r"[^\w\s,.;:!?'\"\-()/&@]", text)) > word_count * 0.1
        clean = not excessive_whitespace and not excessive_special
        if clean and is_extractable:
            score += 2.0

        return min(score, 10.0), checks

    def _check_content_relevance(
        self, text: str, parsed_jd: ParsedJD
    ) -> tuple[float, list[CoverLetterCheck]]:
        checks: list[CoverLetterCheck] = []
        score = 0.0
        text_lower = text.lower()

        # Keyword overlap with JD required skills
        jd_keywords = [s.lower() for s in parsed_jd.required.skills]
        matched_keywords = [k for k in jd_keywords if k in text_lower]
        keyword_overlap = len(matched_keywords) >= 3
        checks.append(
            CoverLetterCheck(
                name="keyword_overlap",
                passed=keyword_overlap,
                message=(
                    f"Found {len(matched_keywords)} JD keywords in cover letter."
                    if keyword_overlap
                    else f"Only {len(matched_keywords)} JD keywords found — aim for at least 3."
                ),
            )
        )
        if jd_keywords:
            ratio = len(matched_keywords) / len(jd_keywords)
            score += min(ratio * 10.0, 5.0)

        # Job title referenced
        if parsed_jd.title and parsed_jd.title.lower() in text_lower:
            score += 2.0

        # Responsibilities overlap
        resp_matches = sum(
            1
            for r in parsed_jd.responsibilities
            if any(word.lower() in text_lower for word in r.split() if len(word) > 4)
        )
        if resp_matches > 0:
            score += min(resp_matches * 0.5, 3.0)

        return min(score, 10.0), checks

    def _check_structure(
        self, text: str
    ) -> tuple[float, list[CoverLetterCheck]]:
        checks: list[CoverLetterCheck] = []
        score = 0.0

        # Greeting / salutation
        lines = text.strip().splitlines()
        first_lines = "\n".join(lines[:3]) if lines else ""
        has_greeting = bool(_GREETING_PATTERNS.search(first_lines))
        checks.append(
            CoverLetterCheck(
                name="has_greeting",
                passed=has_greeting,
                message=(
                    "Greeting/salutation found."
                    if has_greeting
                    else "Add a greeting such as 'Dear Hiring Manager' at the start."
                ),
            )
        )
        if has_greeting:
            score += 1.0

        # Closing
        last_lines = "\n".join(lines[-5:]) if lines else ""
        has_closing = bool(_CLOSING_PATTERNS.search(last_lines))
        checks.append(
            CoverLetterCheck(
                name="has_closing",
                passed=has_closing,
                message=(
                    "Closing/sign-off found."
                    if has_closing
                    else "Add a professional closing such as 'Kind regards' before your name."
                ),
            )
        )
        if has_closing:
            score += 1.0

        # Paragraph structure (2-4 body paragraphs ideal)
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
        para_count = len(paragraphs)
        good_paragraphs = 2 <= para_count <= 6
        if good_paragraphs:
            score += 1.0

        # Professional tone
        has_casual = bool(_CASUAL_INDICATORS.search(text))
        checks.append(
            CoverLetterCheck(
                name="professional_tone",
                passed=not has_casual,
                message=(
                    "Professional tone maintained."
                    if not has_casual
                    else "Remove casual language — use a professional tone throughout."
                ),
            )
        )
        if not has_casual:
            score += 1.0

        # Name present (heuristic: check for a capitalised name-like pattern in first/last lines)
        name_pattern = re.compile(r"\b[A-Z][a-z]+\s+[A-Z][a-z]+\b")
        name_found = bool(name_pattern.search(first_lines)) or bool(
            name_pattern.search(last_lines)
        )
        checks.append(
            CoverLetterCheck(
                name="name_present",
                passed=name_found,
                message=(
                    "Name detected in the cover letter."
                    if name_found
                    else "Include your full name in the cover letter."
                ),
            )
        )
        if name_found:
            score += 1.0

        return min(score, 5.0), checks

    def _check_consistency(
        self, text: str, candidate: CandidateRecord
    ) -> tuple[float, list[CoverLetterCheck]]:
        checks: list[CoverLetterCheck] = []
        score = 0.0
        text_lower = text.lower()

        # Name matches CV
        cv_name = candidate.contact.name
        name_match = bool(cv_name and cv_name.lower() in text_lower)
        if cv_name:
            checks.append(
                CoverLetterCheck(
                    name="name_consistent",
                    passed=name_match,
                    message=(
                        "Name matches CV."
                        if name_match
                        else "Cover letter name does not match your CV — ensure consistency."
                    ),
                )
            )
            if name_match:
                score += 1.5

        # Contact info consistency (email)
        cv_email = candidate.contact.email
        email_match = bool(cv_email and cv_email.lower() in text_lower)
        if cv_email:
            checks.append(
                CoverLetterCheck(
                    name="email_consistent",
                    passed=email_match,
                    message=(
                        "Email matches CV."
                        if email_match
                        else "Consider including your email address to match your CV contact info."
                    ),
                )
            )
            if email_match:
                score += 0.5

        # Skills alignment
        cv_skills = [s.name.lower() for s in candidate.skills]
        matched_skills = [s for s in cv_skills if s in text_lower]
        skills_aligned = len(matched_skills) >= min(3, len(cv_skills)) if cv_skills else True
        if cv_skills:
            checks.append(
                CoverLetterCheck(
                    name="skills_aligned",
                    passed=skills_aligned,
                    message=(
                        f"Cover letter mentions {len(matched_skills)} of your CV skills."
                        if skills_aligned
                        else "Mention more of your CV skills in the cover letter for consistency."
                    ),
                )
            )
            ratio = len(matched_skills) / len(cv_skills)
            score += min(ratio * 3.0, 2.0)

        # Experience company mentions
        cv_companies = [
            e.company.lower() for e in candidate.experience if e.company
        ]
        company_matches = sum(1 for c in cv_companies if c in text_lower)
        if cv_companies:
            has_company = company_matches > 0
            checks.append(
                CoverLetterCheck(
                    name="experience_consistent",
                    passed=has_company,
                    message=(
                        "Cover letter references your work experience."
                        if has_company
                        else "Consider mentioning your recent employer to reinforce your CV."
                    ),
                )
            )
            if has_company:
                score += 1.0

        return min(score, 5.0), checks
