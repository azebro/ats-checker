from __future__ import annotations

import csv
import logging
from pathlib import Path

from ats_checker.taxonomy.crosswalk import CrosswalkMapping, CrosswalkRepository
from ats_checker.taxonomy.esco_index import ESCOIndex, ESCOSkill
from ats_checker.taxonomy.uk_soc import SOCOccupation, UKSOCIndex

logger = logging.getLogger(__name__)


class TaxonomyLoader:
    """Load processed taxonomy CSV files with bootstrap fallback."""

    @classmethod
    def load_esco_index(cls, data_dir: Path) -> ESCOIndex:
        csv_path = Path(data_dir) / "esco_skills.csv"
        if not csv_path.exists():
            logger.warning("ESCO taxonomy CSV missing at %s; using bootstrap data.", csv_path)
            return ESCOIndex()

        skills: list[ESCOSkill] = []
        seen_uris: set[str] = set()
        for row_num, row in cls._read_rows(
            csv_path,
            required={"uri", "preferred_label", "alt_labels", "category", "description"},
        ):
            uri = cls._required_value(row, "uri", row_num, csv_path)
            preferred_label = cls._required_value(row, "preferred_label", row_num, csv_path)
            if uri in seen_uris:
                raise ValueError(f"Duplicate ESCO URI '{uri}' in {csv_path}:{row_num}")
            seen_uris.add(uri)
            alt_labels = [
                label.strip() for label in row.get("alt_labels", "").split("|") if label.strip()
            ]
            skills.append(
                ESCOSkill(
                    uri=uri,
                    preferred_label=preferred_label,
                    alt_labels=alt_labels,
                    category=cls._required_value(row, "category", row_num, csv_path),
                    description=cls._required_value(
                        row,
                        "description",
                        row_num,
                        csv_path,
                    ),
                )
            )
        return ESCOIndex(skills)

    @classmethod
    def load_soc_index(cls, data_dir: Path) -> UKSOCIndex:
        csv_path = Path(data_dir) / "uk_soc_2020.csv"
        if not csv_path.exists():
            logger.warning("UK SOC CSV missing at %s; using bootstrap data.", csv_path)
            return UKSOCIndex()

        occupations: list[SOCOccupation] = []
        seen_codes: set[str] = set()
        for row_num, row in cls._read_rows(
            csv_path,
            required={"code", "title", "group", "description"},
        ):
            code = cls._required_value(row, "code", row_num, csv_path)
            group = cls._required_value(row, "group", row_num, csv_path)
            if code in seen_codes:
                raise ValueError(f"Duplicate SOC code '{code}' in {csv_path}:{row_num}")
            if len(code) != 4 or not code.isdigit():
                raise ValueError(f"Invalid SOC code '{code}' in {csv_path}:{row_num}")
            if group not in set("123456789"):
                raise ValueError(f"Invalid SOC group '{group}' in {csv_path}:{row_num}")
            seen_codes.add(code)
            occupations.append(
                SOCOccupation(
                    code=code,
                    title=cls._required_value(row, "title", row_num, csv_path),
                    group=group,
                    description=cls._required_value(
                        row,
                        "description",
                        row_num,
                        csv_path,
                    ),
                )
            )
        return UKSOCIndex(occupations)

    @classmethod
    def load_crosswalk(cls, data_dir: Path) -> CrosswalkRepository:
        csv_path = Path(data_dir) / "crosswalk.csv"
        if not csv_path.exists():
            logger.warning("Crosswalk CSV missing at %s; using bootstrap data.", csv_path)
            return CrosswalkRepository()

        allowed_relations = {"exact", "close", "related"}
        allowed_status = {"approved", "pending", "rejected"}
        mappings: list[CrosswalkMapping] = []
        seen_pairs: set[tuple[str, str]] = set()
        for row_num, row in cls._read_rows(
            csv_path,
            required={
                "soc_code",
                "esco_uri",
                "relation_type",
                "confidence",
                "provenance",
                "reviewer_status",
            },
        ):
            soc_code = cls._required_value(row, "soc_code", row_num, csv_path)
            esco_uri = cls._required_value(row, "esco_uri", row_num, csv_path)
            relation_type = cls._required_value(
                row,
                "relation_type",
                row_num,
                csv_path,
            )
            reviewer_status = cls._required_value(
                row,
                "reviewer_status",
                row_num,
                csv_path,
            )
            if len(soc_code) != 4 or not soc_code.isdigit():
                raise ValueError(f"Invalid SOC code '{soc_code}' in {csv_path}:{row_num}")
            if relation_type not in allowed_relations:
                raise ValueError(f"Invalid relation_type '{relation_type}' in {csv_path}:{row_num}")
            if reviewer_status not in allowed_status:
                raise ValueError(
                    f"Invalid reviewer_status '{reviewer_status}' in {csv_path}:{row_num}"
                )
            pair = (soc_code, esco_uri)
            if pair in seen_pairs:
                raise ValueError(f"Duplicate crosswalk mapping {pair!r} in {csv_path}:{row_num}")
            seen_pairs.add(pair)
            confidence = float(cls._required_value(row, "confidence", row_num, csv_path))
            if not 0.0 <= confidence <= 1.0:
                raise ValueError(f"Invalid confidence '{confidence}' in {csv_path}:{row_num}")
            mappings.append(
                CrosswalkMapping(
                    soc_code=soc_code,
                    esco_uri=esco_uri,
                    relation_type=relation_type,
                    confidence=confidence,
                    provenance=cls._required_value(
                        row,
                        "provenance",
                        row_num,
                        csv_path,
                    ),
                    reviewer_status=reviewer_status,
                )
            )
        return CrosswalkRepository(mappings)

    @classmethod
    def load_all(
        cls,
        data_dir: Path,
    ) -> tuple[ESCOIndex, UKSOCIndex, CrosswalkRepository]:
        return (
            cls.load_esco_index(data_dir),
            cls.load_soc_index(data_dir),
            cls.load_crosswalk(data_dir),
        )

    @staticmethod
    def _read_rows(
        csv_path: Path,
        *,
        required: set[str],
    ) -> list[tuple[int, dict[str, str]]]:
        with csv_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            headers = set(reader.fieldnames or [])
            missing = required - headers
            if missing:
                names = ", ".join(sorted(missing))
                raise ValueError(f"Missing columns in {csv_path}: {names}")
            return [
                (
                    row_num,
                    {
                        key: (value.strip() if isinstance(value, str) else "")
                        for key, value in row.items()
                    },
                )
                for row_num, row in enumerate(reader, start=2)
            ]

    @staticmethod
    def _required_value(
        row: dict[str, str],
        field: str,
        row_num: int,
        csv_path: Path,
    ) -> str:
        value = row.get(field, "").strip()
        if not value:
            raise ValueError(f"Missing value for '{field}' in {csv_path}:{row_num}")
        return value
