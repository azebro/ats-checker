from __future__ import annotations

import re
from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator


def utc_now() -> datetime:
    return datetime.now(UTC)


DEFAULT_UK_HEADING_SYNONYMS: dict[str, list[str]] = {
    "experience": [
        "work experience",
        "employment history",
        "professional experience",
        "work history",
        "career history",
    ],
    "education": [
        "academic background",
        "qualifications",
        "academic qualifications",
        "educational background",
    ],
    "skills": [
        "technical skills",
        "core competencies",
        "competencies",
        "areas of expertise",
        "proficiencies",
        "key skills",
        "core skills",
    ],
    "summary": [
        "professional summary",
        "objective",
        "career objective",
        "profile",
        "about me",
        "personal statement",
        "personal profile",
    ],
    "certifications": [
        "certificates",
        "licenses",
        "professional certifications",
        "credentials",
        "professional qualifications",
    ],
    "projects": ["personal projects", "key projects", "notable projects"],
    "languages": ["language skills"],
    "publications": ["papers", "research"],
    "references": ["references"],
    "contact": ["contact information", "personal information"],
}


class ModelBase(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True, populate_by_name=True)


class FileFormat(StrEnum):
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    RTF = "rtf"
    IMAGE = "image"
    UNKNOWN = "unknown"


class SeverityLevel(StrEnum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class ScoringMode(StrEnum):
    STANDALONE = "standalone"
    FULL_SCORE = "full_score"


class JobStatus(StrEnum):
    QUEUED = "queued"
    LEASED = "leased"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"
    EXPIRED = "expired"
    DELETED = "deleted"
    DEAD_LETTERED = "dead_lettered"


class JobStage(StrEnum):
    TRIAGE = "triage"
    LAYOUT = "layout"
    EXTRACTION = "extraction"
    MATCHING = "matching"
    SCORING = "scoring"


class PhotoPolicy(StrEnum):
    DISCOURAGED = "discouraged"
    OPTIONAL = "optional"
    COMMON = "common"
    AVOID = "avoid"


class MarketProfile(ModelBase):
    profile_id: str = "uk"
    name: str = "United Kingdom"
    max_pages: int = 2
    photo_policy: PhotoPolicy = PhotoPolicy.DISCOURAGED
    date_format: str = "Month YYYY"
    languages: list[str] = Field(default_factory=lambda: ["en"])
    validation_rules: dict[str, Any] = Field(default_factory=dict)
    heading_synonyms: dict[str, list[str]] = Field(
        default_factory=lambda: DEFAULT_UK_HEADING_SYNONYMS.copy()
    )

    @classmethod
    def uk_default(cls) -> MarketProfile:
        return cls()


class MarketContext(ModelBase):
    profile: MarketProfile = Field(default_factory=MarketProfile.uk_default)
    cv_language: str | None = None
    jd_language: str | None = None
    europass_detected: bool = False


class FileInput(ModelBase):
    content: bytes = Field(repr=False)
    filename: str
    content_type: str
    market_context: MarketContext = Field(default_factory=MarketContext)


class ParseResult(ModelBase):
    raw_text: str = ""
    reading_order_text: str = ""
    format: FileFormat = FileFormat.UNKNOWN
    encoding: str = "utf-8"
    page_count: int = 1
    ocr_used: bool = False
    ocr_confidence: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class Section(ModelBase):
    heading: str
    canonical_name: str
    start_pos: int = 0
    end_pos: int = 0
    text: str = ""


class LayoutRisk(ModelBase):
    risk_type: str
    severity: SeverityLevel = SeverityLevel.WARNING
    description: str
    penalty_points: int = 0


class LayoutReport(ModelBase):
    parse_result: ParseResult
    multi_column: bool = False
    has_tables: bool = False
    has_headers_footers: bool = False
    has_text_boxes: bool = False
    image_only_pages: bool = False
    hidden_text_detected: bool = False
    sections: list[Section] = Field(default_factory=list)
    risks: list[LayoutRisk] = Field(default_factory=list)


class ContactInfo(ModelBase):
    name: str | None = Field(default=None, validation_alias=AliasChoices("name", "full_name"))
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    linkedin: str | None = Field(
        default=None, validation_alias=AliasChoices("linkedin", "linkedin_url")
    )
    github: str | None = Field(default=None, validation_alias=AliasChoices("github", "github_url"))

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if not re.fullmatch(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", value, re.IGNORECASE):
            raise ValueError("Invalid email address")
        return value


class WorkEntry(ModelBase):
    title: str | None = Field(default=None, validation_alias=AliasChoices("title", "job_title"))
    company: str | None = Field(
        default=None, validation_alias=AliasChoices("company", "company_name")
    )
    location: str | None = None
    start: date | str | None = Field(
        default=None, validation_alias=AliasChoices("start", "start_date")
    )
    end: date | str | None = Field(default=None, validation_alias=AliasChoices("end", "end_date"))
    duration_months: int | None = None
    description: str = ""
    skills: list[str] = Field(
        default_factory=list, validation_alias=AliasChoices("skills", "extracted_skills")
    )
    soc_code: str | None = None
    soc_title: str | None = None


class EducationEntry(ModelBase):
    degree_type: str | None = None
    field: str | None = Field(
        default=None, validation_alias=AliasChoices("field", "field_of_study")
    )
    institution: str | None = Field(
        default=None, validation_alias=AliasChoices("institution", "institution_name")
    )
    graduation_date: date | str | None = None
    gpa: float | str | None = None


class Skill(ModelBase):
    name: str
    canonical_name: str | None = None
    esco_uri: str | None = None
    category: str | None = None
    proficiency: str | None = None


class Certification(ModelBase):
    name: str
    issuer: str | None = None
    date: date | str | None = None


class Language(ModelBase):
    language: str
    proficiency_cefr: str | None = None


class DateRange(ModelBase):
    start: date
    end: date
    raw_start: str = ""
    raw_end: str = ""
    source_text: str = ""
    is_current: bool = False
    ambiguous: bool = False


class ExperienceSummary(ModelBase):
    years: int = 0
    months: int = 0


class UKFields(ModelBase):
    right_to_work: str | None = None
    notice_period: str | None = None
    driving_licence: str | None = None
    security_clearance: str | None = None


class ExtractionMetadata(ModelBase):
    provider_id: str = "stub"
    model_id: str = "phase-0-placeholder"
    prompt_hash: str = "phase-0"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    fallback_used: bool = False
    token_usage: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0.0, ge=0.0)


class CandidateRecord(ModelBase):
    contact: ContactInfo = Field(default_factory=ContactInfo)
    summary: str = ""
    experience: list[WorkEntry] = Field(default_factory=list)
    education: list[EducationEntry] = Field(default_factory=list)
    skills: list[Skill] = Field(default_factory=list)
    certifications: list[Certification] = Field(default_factory=list)
    languages: list[Language] = Field(default_factory=list)
    total_experience: ExperienceSummary = Field(default_factory=ExperienceSummary)
    uk_fields: UKFields = Field(default_factory=UKFields)
    extraction_meta: ExtractionMetadata = Field(default_factory=ExtractionMetadata)


class Requirements(ModelBase):
    skills: list[str] = Field(default_factory=list)
    education_level: str | None = None
    experience_years: int | None = None
    certifications: list[str] = Field(default_factory=list)
    other: list[str] = Field(default_factory=list)


class Preferences(ModelBase):
    skills: list[str] = Field(default_factory=list)
    education_level: str | None = None
    nice_to_have: list[str] = Field(default_factory=list)


class ParsedJD(ModelBase):
    title: str = ""
    department: str | None = None
    employment_type: str | None = None
    locations: list[str] = Field(default_factory=list)
    required: Requirements = Field(default_factory=Requirements)
    preferred: Preferences = Field(default_factory=Preferences)
    responsibilities: list[str] = Field(default_factory=list)


class SkillMatch(ModelBase):
    skill: str
    match_type: str
    confidence: float = 0.0
    cv_location: str | None = None
    jd_requirement: str | None = None


class MatchResult(ModelBase):
    skill_matches: list[SkillMatch] = Field(default_factory=list)
    missing_required: list[str] = Field(default_factory=list)
    missing_preferred: list[str] = Field(default_factory=list)
    experience_match_score: float = 0.0
    education_match_score: float = 0.0
    overall_match_pct: float = 0.0


class ScoringInput(ModelBase):
    layout_report: LayoutReport
    candidate: CandidateRecord
    match_result: MatchResult | None = None
    market_context: MarketContext = Field(default_factory=MarketContext)


class SubScore(ModelBase):
    name: str
    score: int = 0
    max_score: int = 0
    details: str | None = None


class DimensionScore(ModelBase):
    name: str
    score: int = 0
    max_score: int = 0
    sub_scores: list[SubScore] = Field(default_factory=list)

    @classmethod
    def empty(cls, name: str, max_score: int) -> DimensionScore:
        return cls(name=name, score=0, max_score=max_score)


class DimensionBreakdown(ModelBase):
    parseability: DimensionScore = Field(
        default_factory=lambda: DimensionScore.empty("parseability", 40)
    )
    section_completeness: DimensionScore = Field(
        default_factory=lambda: DimensionScore.empty("section_completeness", 25)
    )
    keyword_alignment: DimensionScore = Field(
        default_factory=lambda: DimensionScore.empty("keyword_alignment", 25)
    )
    consistency: DimensionScore = Field(
        default_factory=lambda: DimensionScore.empty("consistency", 10)
    )


class Penalty(ModelBase):
    name: str
    points: int
    reason: str
    severity: SeverityLevel = SeverityLevel.WARNING


class BinaryCheck(ModelBase):
    name: str
    passed: bool
    severity: SeverityLevel = SeverityLevel.INFO
    message: str


class Recommendation(ModelBase):
    category: str
    severity: SeverityLevel = SeverityLevel.INFO
    message: str
    fix_suggestion: str


class GapItem(ModelBase):
    category: str
    skill: str
    gap_type: str
    suggestion: str
    match_confidence: float = 0.0


class ScoreReport(ModelBase):
    total_score: int = Field(default=0, ge=0, le=100)
    mode: ScoringMode = ScoringMode.STANDALONE
    dimensions: DimensionBreakdown = Field(default_factory=DimensionBreakdown)
    penalties: list[Penalty] = Field(default_factory=list)
    binary_checks: list[BinaryCheck] = Field(default_factory=list)
    recommendations: list[Recommendation] = Field(default_factory=list)
    interpretation_band: str = "Likely Issues"
    gap_analysis: list[GapItem] = Field(default_factory=list)
    score_comparison: dict[str, Any] = Field(default_factory=dict)


class JobError(ModelBase):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    transient: bool = False


class ValidationJob(ModelBase):
    job_id: UUID = Field(default_factory=uuid4)
    status: JobStatus = JobStatus.QUEUED
    current_stage: JobStage | None = None
    blob_uri: str = ""
    market_profile: MarketProfile = Field(default_factory=MarketProfile.uk_default)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime | None = None
    retry_count: int = 0
    error: JobError | None = None
    result: ScoreReport | None = None
    pipeline_version: str = "0.1.0"
    model_id: str | None = None
    prompt_hash: str | None = None
    taxonomy_version: str | None = None
    stage_timings: dict[str, int] = Field(default_factory=dict)
    fallback_used: bool = False
    cost_usd: float = 0.0


class JobArtifact(ModelBase):
    artifact_id: UUID = Field(default_factory=uuid4)
    job_id: UUID
    artifact_type: str
    blob_uri: str
    created_at: datetime = Field(default_factory=utc_now)
    expires_at: datetime


class AuditEvent(ModelBase):
    event_id: UUID = Field(default_factory=uuid4)
    job_id: UUID | None = None
    event_type: str
    actor: str = "system"
    timestamp: datetime = Field(default_factory=utc_now)
    details: str = ""
