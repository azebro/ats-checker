from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CrosswalkMapping:
    soc_code: str
    esco_uri: str
    relation_type: str  # "exact", "close", "related"
    confidence: float
    provenance: str  # "llm-generated", "manual-review", "official"
    reviewer_status: str  # "pending", "approved", "rejected"
    version: str = "1.0"


# ---------------------------------------------------------------------------
# Seed mappings between embedded ESCO skills and UK SOC codes.
# ---------------------------------------------------------------------------
_SEED_MAPPINGS: list[dict[str, object]] = [
    # IT Professionals ↔ IT skills
    {
        "soc": "2136",
        "esco": "http://data.europa.eu/esco/skill/python",
        "rel": "close",
        "conf": 0.85,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2136",
        "esco": "http://data.europa.eu/esco/skill/javascript",
        "rel": "close",
        "conf": 0.85,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2136",
        "esco": "http://data.europa.eu/esco/skill/typescript",
        "rel": "close",
        "conf": 0.80,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2136",
        "esco": "http://data.europa.eu/esco/skill/java",
        "rel": "close",
        "conf": 0.85,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2136",
        "esco": "http://data.europa.eu/esco/skill/csharp",
        "rel": "close",
        "conf": 0.85,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2136",
        "esco": "http://data.europa.eu/esco/skill/testing",
        "rel": "related",
        "conf": 0.70,
        "prov": "llm-generated",
        "status": "pending",
    },
    {
        "soc": "2136",
        "esco": "http://data.europa.eu/esco/skill/git",
        "rel": "related",
        "conf": 0.75,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2136",
        "esco": "http://data.europa.eu/esco/skill/rest-api",
        "rel": "close",
        "conf": 0.80,
        "prov": "llm-generated",
        "status": "approved",
    },
    # Web developers
    {
        "soc": "2137",
        "esco": "http://data.europa.eu/esco/skill/html-css",
        "rel": "exact",
        "conf": 0.95,
        "prov": "manual-review",
        "status": "approved",
    },
    {
        "soc": "2137",
        "esco": "http://data.europa.eu/esco/skill/react",
        "rel": "close",
        "conf": 0.85,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2137",
        "esco": "http://data.europa.eu/esco/skill/angular",
        "rel": "close",
        "conf": 0.85,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2137",
        "esco": "http://data.europa.eu/esco/skill/vue",
        "rel": "close",
        "conf": 0.80,
        "prov": "llm-generated",
        "status": "pending",
    },
    {
        "soc": "2137",
        "esco": "http://data.europa.eu/esco/skill/nodejs",
        "rel": "close",
        "conf": 0.80,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2137",
        "esco": "http://data.europa.eu/esco/skill/ux-design",
        "rel": "related",
        "conf": 0.65,
        "prov": "llm-generated",
        "status": "pending",
    },
    # IT specialist managers
    {
        "soc": "2133",
        "esco": "http://data.europa.eu/esco/skill/cloud-computing",
        "rel": "close",
        "conf": 0.80,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2133",
        "esco": "http://data.europa.eu/esco/skill/cybersecurity",
        "rel": "close",
        "conf": 0.80,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2133",
        "esco": "http://data.europa.eu/esco/skill/databases",
        "rel": "related",
        "conf": 0.70,
        "prov": "llm-generated",
        "status": "approved",
    },
    # IT project managers
    {
        "soc": "2134",
        "esco": "http://data.europa.eu/esco/skill/project-management",
        "rel": "exact",
        "conf": 0.95,
        "prov": "manual-review",
        "status": "approved",
    },
    {
        "soc": "2134",
        "esco": "http://data.europa.eu/esco/skill/agile",
        "rel": "close",
        "conf": 0.85,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2134",
        "esco": "http://data.europa.eu/esco/skill/stakeholder-management",
        "rel": "related",
        "conf": 0.75,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2134",
        "esco": "http://data.europa.eu/esco/skill/risk-management",
        "rel": "related",
        "conf": 0.70,
        "prov": "llm-generated",
        "status": "pending",
    },
    # BA / systems designers
    {
        "soc": "2135",
        "esco": "http://data.europa.eu/esco/skill/business-analysis",
        "rel": "exact",
        "conf": 0.95,
        "prov": "manual-review",
        "status": "approved",
    },
    {
        "soc": "2135",
        "esco": "http://data.europa.eu/esco/skill/microservices",
        "rel": "related",
        "conf": 0.65,
        "prov": "llm-generated",
        "status": "pending",
    },
    # IT Ops / support
    {
        "soc": "3131",
        "esco": "http://data.europa.eu/esco/skill/linux",
        "rel": "close",
        "conf": 0.80,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "3131",
        "esco": "http://data.europa.eu/esco/skill/docker",
        "rel": "related",
        "conf": 0.70,
        "prov": "llm-generated",
        "status": "pending",
    },
    {
        "soc": "3131",
        "esco": "http://data.europa.eu/esco/skill/kubernetes",
        "rel": "related",
        "conf": 0.70,
        "prov": "llm-generated",
        "status": "pending",
    },
    # Engineers
    {
        "soc": "2121",
        "esco": "http://data.europa.eu/esco/skill/cad",
        "rel": "close",
        "conf": 0.85,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2121",
        "esco": "http://data.europa.eu/esco/skill/structural-analysis",
        "rel": "exact",
        "conf": 0.90,
        "prov": "manual-review",
        "status": "approved",
    },
    {
        "soc": "2121",
        "esco": "http://data.europa.eu/esco/skill/bim",
        "rel": "close",
        "conf": 0.80,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2122",
        "esco": "http://data.europa.eu/esco/skill/mechanical-engineering",
        "rel": "exact",
        "conf": 0.95,
        "prov": "manual-review",
        "status": "approved",
    },
    {
        "soc": "2123",
        "esco": "http://data.europa.eu/esco/skill/electrical-engineering",
        "rel": "exact",
        "conf": 0.95,
        "prov": "manual-review",
        "status": "approved",
    },
    # Accountants
    {
        "soc": "2221",
        "esco": "http://data.europa.eu/esco/skill/financial-accounting",
        "rel": "exact",
        "conf": 0.95,
        "prov": "manual-review",
        "status": "approved",
    },
    {
        "soc": "2221",
        "esco": "http://data.europa.eu/esco/skill/budgeting",
        "rel": "related",
        "conf": 0.75,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2221",
        "esco": "http://data.europa.eu/esco/skill/compliance",
        "rel": "related",
        "conf": 0.65,
        "prov": "llm-generated",
        "status": "pending",
    },
    # Management consultants
    {
        "soc": "2222",
        "esco": "http://data.europa.eu/esco/skill/strategic-planning",
        "rel": "close",
        "conf": 0.85,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2222",
        "esco": "http://data.europa.eu/esco/skill/change-management",
        "rel": "close",
        "conf": 0.80,
        "prov": "llm-generated",
        "status": "approved",
    },
    # Nursing
    {
        "soc": "2231",
        "esco": "http://data.europa.eu/esco/skill/nursing",
        "rel": "exact",
        "conf": 0.95,
        "prov": "manual-review",
        "status": "approved",
    },
    {
        "soc": "2231",
        "esco": "http://data.europa.eu/esco/skill/patient-care",
        "rel": "close",
        "conf": 0.90,
        "prov": "manual-review",
        "status": "approved",
    },
    {
        "soc": "2231",
        "esco": "http://data.europa.eu/esco/skill/infection-control",
        "rel": "related",
        "conf": 0.75,
        "prov": "llm-generated",
        "status": "approved",
    },
    # Teaching
    {
        "soc": "2314",
        "esco": "http://data.europa.eu/esco/skill/teaching",
        "rel": "exact",
        "conf": 0.95,
        "prov": "manual-review",
        "status": "approved",
    },
    {
        "soc": "2314",
        "esco": "http://data.europa.eu/esco/skill/curriculum-development",
        "rel": "close",
        "conf": 0.85,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2314",
        "esco": "http://data.europa.eu/esco/skill/assessment",
        "rel": "close",
        "conf": 0.80,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "2315",
        "esco": "http://data.europa.eu/esco/skill/teaching",
        "rel": "exact",
        "conf": 0.95,
        "prov": "manual-review",
        "status": "approved",
    },
    {
        "soc": "2315",
        "esco": "http://data.europa.eu/esco/skill/special-needs",
        "rel": "related",
        "conf": 0.70,
        "prov": "llm-generated",
        "status": "pending",
    },
    # Marketing/sales directors
    {
        "soc": "1132",
        "esco": "http://data.europa.eu/esco/skill/marketing",
        "rel": "close",
        "conf": 0.85,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "1132",
        "esco": "http://data.europa.eu/esco/skill/sales",
        "rel": "close",
        "conf": 0.85,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "1132",
        "esco": "http://data.europa.eu/esco/skill/leadership",
        "rel": "related",
        "conf": 0.70,
        "prov": "llm-generated",
        "status": "approved",
    },
    # Graphic designers
    {
        "soc": "3421",
        "esco": "http://data.europa.eu/esco/skill/ui-design",
        "rel": "close",
        "conf": 0.80,
        "prov": "llm-generated",
        "status": "approved",
    },
    {
        "soc": "3421",
        "esco": "http://data.europa.eu/esco/skill/creativity",
        "rel": "related",
        "conf": 0.65,
        "prov": "llm-generated",
        "status": "pending",
    },
]


class CrosswalkRepository:
    """Bidirectional ESCO ↔ UK SOC mapping repository."""

    def __init__(self, mappings: list[CrosswalkMapping] | None = None) -> None:
        self._mappings: list[CrosswalkMapping] = []
        self._by_soc: dict[str, list[CrosswalkMapping]] = {}
        self._by_esco: dict[str, list[CrosswalkMapping]] = {}
        self._load(mappings)

    def _load(self, mappings: list[CrosswalkMapping] | None) -> None:
        if mappings is None:
            source = [
                CrosswalkMapping(
                    soc_code=str(entry["soc"]),
                    esco_uri=str(entry["esco"]),
                    relation_type=str(entry["rel"]),
                    confidence=float(entry["conf"]),  # type: ignore[arg-type]
                    provenance=str(entry["prov"]),
                    reviewer_status=str(entry["status"]),
                )
                for entry in _SEED_MAPPINGS
            ]
        else:
            source = mappings
        for mapping in source:
            self._mappings.append(mapping)
            if mapping.soc_code not in self._by_soc:
                self._by_soc[mapping.soc_code] = []
            self._by_soc[mapping.soc_code].append(mapping)
            if mapping.esco_uri not in self._by_esco:
                self._by_esco[mapping.esco_uri] = []
            self._by_esco[mapping.esco_uri].append(mapping)

    def map_soc_to_esco(self, soc_code: str) -> list[CrosswalkMapping]:
        return list(self._by_soc.get(soc_code.strip(), []))

    def map_esco_to_soc(self, esco_uri: str) -> list[CrosswalkMapping]:
        return list(self._by_esco.get(esco_uri.strip(), []))

    def get_mappings_by_confidence(
        self,
        min_confidence: float,
    ) -> list[CrosswalkMapping]:
        return [m for m in self._mappings if m.confidence >= min_confidence]

    @property
    def mappings(self) -> list[CrosswalkMapping]:
        return list(self._mappings)
