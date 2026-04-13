from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ATSProfile:
    """Configuration for simulating a specific ATS vendor's behavior."""
    vendor_id: str
    vendor_name: str
    description: str
    # Weight multipliers for each scoring dimension (override defaults)
    parseability_weight: float = 1.0
    section_weight: float = 1.0
    keyword_weight: float = 1.0
    consistency_weight: float = 1.0
    # Vendor-specific penalty sensitivities
    multi_column_penalty: float = 1.0  # 1.0 = standard, 2.0 = double penalty
    table_penalty: float = 1.0
    header_footer_penalty: float = 1.0
    creative_heading_penalty: float = 1.0
    graphic_penalty: float = 1.0
    # Parsing capabilities
    handles_tables: bool = True
    handles_columns: bool = True
    handles_images: bool = False
    handles_headers: bool = True
    pdf_native: bool = True
    docx_native: bool = True
    # Matching behavior
    exact_match_only: bool = False  # Some ATS only do exact keyword matching
    synonym_aware: bool = True
    # Region focus
    regions: list[str] = field(default_factory=lambda: ["global"])


class ATSProfileRegistry:
    """Registry of ATS vendor profiles."""
    
    def __init__(self) -> None:
        self._profiles: dict[str, ATSProfile] = {}
        self._register_defaults()
    
    def _register_defaults(self) -> None:
        defaults = [
            # Global/UK ATS vendors (9)
            ATSProfile(
                vendor_id="workday",
                vendor_name="Workday Recruiting",
                description=(
                    "Strict parsing. High penalty for complex layouts, tables. "
                    "Keyword-heavy scoring. Good PDF support."
                ),
                keyword_weight=1.3,
                multi_column_penalty=2.0,
                table_penalty=1.5,
                handles_columns=False,
            ),
            ATSProfile(
                vendor_id="taleo",
                vendor_name="Oracle Taleo",
                description=(
                    "Legacy system. Very strict on format. Prefers simple layouts. "
                    "Poor table handling."
                ),
                parseability_weight=1.3,
                multi_column_penalty=2.0,
                table_penalty=2.0,
                handles_tables=False,
                handles_columns=False,
                creative_heading_penalty=2.0,
            ),
            ATSProfile(
                vendor_id="greenhouse",
                vendor_name="Greenhouse",
                description="Modern, developer-friendly. Good parsing. Handles most formats well.",
                parseability_weight=0.9,
                keyword_weight=1.1,
                handles_tables=True,
                handles_columns=True,
                synonym_aware=True,
            ),
            ATSProfile(
                vendor_id="lever",
                vendor_name="Lever",
                description=(
                    "Similar to Greenhouse. Good parsing capabilities. "
                    "Skills-focused matching."
                ),
                keyword_weight=1.2,
                synonym_aware=True,
                handles_tables=True,
            ),
            ATSProfile(
                vendor_id="icims",
                vendor_name="iCIMS",
                description="Mid-range parsing. Some layout issues. Keyword-focused.",
                multi_column_penalty=1.5,
                keyword_weight=1.2,
                creative_heading_penalty=1.5,
            ),
            ATSProfile(
                vendor_id="successfactors",
                vendor_name="SAP SuccessFactors",
                description="Enterprise-grade. Reasonable parsing but strict on format.",
                parseability_weight=1.1,
                section_weight=1.1,
                multi_column_penalty=1.5,
            ),
            ATSProfile(
                vendor_id="bullhorn",
                vendor_name="Bullhorn",
                description="Recruitment agency focused. Good CV parsing.",
                keyword_weight=1.1,
                synonym_aware=True,
                regions=["global", "uk"],
            ),
            ATSProfile(
                vendor_id="trac",
                vendor_name="NHS Trac",
                description=(
                    "UK NHS recruitment. Very structured expectations. "
                    "Section-heavy scoring."
                ),
                section_weight=1.3,
                consistency_weight=1.2,
                creative_heading_penalty=2.0,
                exact_match_only=True,
                regions=["uk"],
            ),
            ATSProfile(
                vendor_id="oleeo",
                vendor_name="Oleeo",
                description="UK public sector. Structured hiring.",
                section_weight=1.2,
                keyword_weight=1.1,
                exact_match_only=True,
                regions=["uk"],
            ),
            
            # European ATS vendors (4)
            ATSProfile(
                vendor_id="personio",
                vendor_name="Personio",
                description="DACH region. Good multilingual support.",
                synonym_aware=True,
                regions=["dach", "eu"],
            ),
            ATSProfile(
                vendor_id="teamtailor",
                vendor_name="Teamtailor",
                description="Nordic region. Modern, good parsing.",
                parseability_weight=0.9,
                keyword_weight=1.1,
                synonym_aware=True,
                regions=["nordics", "eu"],
            ),
            ATSProfile(
                vendor_id="smartrecruiters",
                vendor_name="SmartRecruiters",
                description="Global/EU. Modern platform.",
                synonym_aware=True,
                handles_tables=True,
                regions=["global", "eu"],
            ),
            ATSProfile(
                vendor_id="tribepad",
                vendor_name="Tribepad",
                description="UK recruitment. Mid-range.",
                keyword_weight=1.1,
                multi_column_penalty=1.5,
                regions=["uk"],
            ),
        ]
        
        for profile in defaults:
            self._profiles[profile.vendor_id] = profile

    def get(self, vendor_id: str) -> ATSProfile | None:
        return self._profiles.get(vendor_id)
        
    def list_profiles(self) -> list[ATSProfile]:
        return list(self._profiles.values())
        
    def get_by_region(self, region: str) -> list[ATSProfile]:
        return [p for p in self._profiles.values() if region in p.regions]
