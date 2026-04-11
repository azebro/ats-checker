from __future__ import annotations

import calendar
import re
from datetime import UTC, date, datetime

from ats_checker.core.models import DateRange, ExperienceSummary

_MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}
_MONTH_PATTERN = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)
_PRESENT_PATTERN = r"(?:present|current|now|ongoing|today|till\s+date)"
_DATE_TOKEN_PATTERN = (
    rf"(?:\d{{1,2}}/\d{{1,2}}/\d{{4}}|{_MONTH_PATTERN}\s+\d{{4}}|\d{{1,2}}/\d{{4}}|\d{{4}})"
)
DATE_RANGE_RE = re.compile(
    rf"(?P<start>{_DATE_TOKEN_PATTERN})\s*(?:-|–|—|to)\s*(?P<end>{_DATE_TOKEN_PATTERN}|{_PRESENT_PATTERN})",
    re.IGNORECASE,
)


class DateExtractor:
    """Parse CV date ranges and summarise total non-overlapping experience."""

    def extract_date_ranges(self, text: str) -> list[DateRange]:
        ranges: list[DateRange] = []
        for match in DATE_RANGE_RE.finditer(text):
            start_token = match.group("start")
            end_token = match.group("end")
            start = self._parse_date_token(start_token, is_end=False)
            end = self._parse_date_token(end_token, is_end=True)
            if start is None or end is None or start > end:
                continue
            ranges.append(
                DateRange(
                    start=start,
                    end=end,
                    raw_start=start_token,
                    raw_end=end_token,
                    source_text=match.group(0),
                    is_current=self._is_present(end_token),
                    ambiguous=self._is_ambiguous_numeric_date(start_token)
                    or self._is_ambiguous_numeric_date(end_token),
                )
            )
        return ranges

    def extract_ranges(self, text: str) -> list[tuple[str, str]]:
        return [(range_.raw_start, range_.raw_end) for range_ in self.extract_date_ranges(text)]

    def calculate_experience(self, ranges: list[DateRange]) -> ExperienceSummary:
        if not ranges:
            return ExperienceSummary()

        total_months = sum(self._month_span(range_) for range_ in self._merge_ranges(ranges))
        years, months = divmod(total_months, 12)
        return ExperienceSummary(years=years, months=months)

    def find_gaps(self, ranges: list[DateRange]) -> list[DateRange]:
        merged = self._merge_ranges(ranges)
        gaps: list[DateRange] = []
        for current, upcoming in zip(merged, merged[1:], strict=False):
            gap_start_index = self._month_index(current.end) + 1
            gap_end_index = self._month_index(upcoming.start) - 1
            if gap_start_index > gap_end_index:
                continue
            gap_start_year = gap_start_index // 12
            gap_start_month = (gap_start_index % 12) + 1
            gap_end_year = gap_end_index // 12
            gap_end_month = (gap_end_index % 12) + 1
            gap_start = date(gap_start_year, gap_start_month, 1)
            gap_end = date(
                gap_end_year,
                gap_end_month,
                calendar.monthrange(gap_end_year, gap_end_month)[1],
            )
            gaps.append(DateRange(start=gap_start, end=gap_end))
        return gaps

    def _merge_ranges(self, ranges: list[DateRange]) -> list[DateRange]:
        ordered = sorted(ranges, key=lambda item: (item.start, item.end))
        merged: list[DateRange] = []
        for range_ in ordered:
            if not merged:
                merged.append(range_)
                continue
            previous = merged[-1]
            if self._month_index(range_.start) <= self._month_index(previous.end) + 1:
                if range_.end > previous.end:
                    merged[-1] = previous.model_copy(update={"end": range_.end})
                continue
            merged.append(range_)
        return merged

    @staticmethod
    def _month_index(value: date) -> int:
        return value.year * 12 + (value.month - 1)

    def _month_span(self, range_: DateRange) -> int:
        return self._month_index(range_.end) - self._month_index(range_.start) + 1

    @staticmethod
    def _is_present(token: str) -> bool:
        return bool(re.fullmatch(_PRESENT_PATTERN, token.strip(), re.IGNORECASE))

    @staticmethod
    def _is_ambiguous_numeric_date(token: str) -> bool:
        match = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", token.strip())
        if not match:
            return False
        first = int(match.group(1))
        second = int(match.group(2))
        return first <= 12 and second <= 12

    def _parse_date_token(self, token: str, *, is_end: bool) -> date | None:
        cleaned = token.strip()
        if self._is_present(cleaned):
            return datetime.now(UTC).date()

        if iso_match := re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", cleaned):
            return date(
                int(iso_match.group(1)),
                int(iso_match.group(2)),
                int(iso_match.group(3)),
            )

        if full_match := re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", cleaned):
            return date(
                int(full_match.group(3)),
                int(full_match.group(2)),
                int(full_match.group(1)),
            )

        if month_match := re.fullmatch(r"(\d{1,2})/(\d{4})", cleaned):
            month = int(month_match.group(1))
            year = int(month_match.group(2))
            day = calendar.monthrange(year, month)[1] if is_end else 1
            return date(year, month, day)

        if year_match := re.fullmatch(r"(\d{4})", cleaned):
            year = int(year_match.group(1))
            return date(year, 12, 31) if is_end else date(year, 1, 1)

        if named_match := re.fullmatch(rf"({_MONTH_PATTERN})\s+(\d{{4}})", cleaned, re.IGNORECASE):
            month = _MONTHS[named_match.group(1).lower()]
            year = int(named_match.group(2))
            day = calendar.monthrange(year, month)[1] if is_end else 1
            return date(year, month, day)

        return None
