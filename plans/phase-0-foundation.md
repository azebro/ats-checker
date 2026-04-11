# Phase 0: Foundation — IaC + Project Scaffold + CI/CD

[← Overview](00-overview.md) | [Phase 1: MVP →](phase-1-mvp.md)

---

## 0.1 — Azure Infrastructure (Bicep)

**Deliverables:**
- Bicep modules for all Azure resources with parameterized dev/test/prod configs
- Logical parity across all three environments (same modules, different SKUs)
- Private networking (VNet + private endpoints for SQL, ACR, AI Foundry)
- Managed Identity for inter-service auth (no connection strings in code)

**Azure Resources per Environment:**

| Resource | Purpose | SKU |
|----------|---------|-----|
| Resource Group | Container for all resources | `rg-ats-checker-{env}` |
| Azure Container Apps Environment | API + worker hosting | Consumption plan |
| Azure Container Apps (API) | FastAPI backend | 0.5 vCPU / 1 Gi min |
| Azure Container Apps (Worker) | Async CV processing (queue-triggered) | 1 vCPU / 2 Gi |
| Azure Container Registry | Docker images | Basic |
| Azure SQL Database | CV results, job status, user data, audit log | S0 (10 DTU) dev/test; S1+ prod |
| Azure Blob Storage | Uploaded CVs/JDs (short TTL, encrypted), OCR intermediates | LRS dev/test; GRS prod |
| Azure AI Search | ESCO/SOC taxonomy index, skill synonym search | Free dev/test; Basic prod |
| Azure AI Foundry | Multi-model LLM access (GPT-4o, Claude) | Pay-per-use |
| GPU VM / Container Instance | Surya OCR + local NER | Shared on-demand dev/test; dedicated NC-series prod |
| Azure Key Vault | Secrets, API keys, certificates | Standard |
| Azure Application Insights | APM, tracing, metrics | Pay-per-use |
| Log Analytics Workspace | Centralized logging | Per-GB |
| Azure Service Bus | Job queue for async CV processing | Basic |
| Virtual Network | Private networking | /16 with subnets |
| Managed Identity | Service-to-service auth | System-assigned |

**Bicep Module Dependency Order:**
```
networking → managed-identity → key-vault → log-analytics → app-insights →
container-registry → sql-database → storage-account → ai-search → ai-foundry →
service-bus → gpu-compute → container-apps
```

**Environment Sizing (Logical Parity — same modules, different SKUs):**

| Resource | Dev | Test | Prod |
|----------|-----|------|------|
| Container Apps | 0.25 vCPU / 0.5 Gi | 0.5 vCPU / 1 Gi | 1 vCPU / 2 Gi (auto-scale) |
| Azure SQL | S0 (10 DTU) | S0 (10 DTU) | S1+ (20+ DTU) |
| AI Search | Free | Free | Basic |
| GPU | Shared on-demand ACI | Shared on-demand ACI | Dedicated NC-series VM |
| Blob Storage | LRS | LRS | GRS |
| Service Bus | Basic | Basic | Standard |

**CI/CD Networking:** Use Azure-managed GitHub Actions runners with VNet integration for accessing private endpoints. Alternatively, configure controlled public ingress with IP restrictions for dev/test smoke tests.

---

## 0.2 — Project Scaffold

**Deliverables:**
- Python 3.13 project with `uv` and `pyproject.toml`
- FastAPI application skeleton with health endpoint
- Pydantic domain models for Candidate Record, JD, Score Report
- Core config module (Azure Key Vault integration, environment-aware settings)
- LLM capability abstractions: `StructuredExtractor[T]`, `JDParser`, `ExplanationGenerator` interfaces with `ExtractionResult[T]` return type (provider_id, model_id, prompt_hash, confidence, fallback_used, token_usage, cost_usd)
- Pipeline orchestrator skeleton (5 stages, each a no-op returning typed stubs)
- **Async job infrastructure:** Service Bus queue integration, job status table (Azure SQL) implementing full state machine (`queued → leased → processing → completed | failed | retrying | expired | deleted | dead_lettered`), `POST /api/v1/cv/validate` uploads to Blob Storage and returns job ID, `GET /api/v1/jobs/{id}` polls status/result with stage progress, idempotency keys, retry policy (3 attempts with exponential backoff), dead-letter queue handling
- **Privacy-by-design baseline:** redaction pipeline (strip photo, DOB, nationality, marital status before LLM calls), ephemeral processing with 24h TTL on Blob Storage uploads, processor inventory documenting Azure AI Foundry as sub-processor, `AuditEvent` entity for logging all data operations
- **Upload security:** MIME sniffing validation, malformed PDF/DOCX rejection, macro detection, file-bomb/decompression limits, max file size enforcement
- Docker multi-stage build (slim runtime image)
- `docker-compose.yml` for local development
- `Makefile` with developer shortcuts

**Core Pydantic Models (from architecture.md §3–§15):**
```
# Stage contracts (per architecture §3)
FileInput:
  content: bytes, filename: str, content_type: str
  market_context: MarketContext

MarketContext:
  profile: MarketProfile (default: UK)
  cv_language: str | None
  jd_language: str | None
  europass_detected: bool

ParseResult:
  raw_text, reading_order_text: str
  format: FileFormat, encoding: str, page_count: int
  ocr_used: bool, ocr_confidence: float | None
  metadata: dict

LayoutReport:
  parse_result: ParseResult
  multi_column, has_tables, has_headers_footers, has_text_boxes, image_only_pages, hidden_text_detected: bool
  sections: list[Section], risks: list[LayoutRisk]

Section:
  heading, canonical_name: str, start_pos, end_pos: int, text: str

LayoutRisk:
  risk_type, severity, description: str, penalty_points: int

# Domain models (per architecture §4)
CandidateRecord:
  contact: ContactInfo (name, email, phone, location, linkedin, github)
  summary: str
  experience: list[WorkEntry] (title, company, location, start, end, duration_months, description, skills)
  education: list[EducationEntry] (degree_type, field, institution, graduation_date, gpa)
  skills: list[Skill] (name, canonical_name, esco_uri, category, proficiency)
  certifications: list[Certification] (name, issuer, date)
  languages: list[Language] (language, proficiency_cefr)
  total_experience: ExperienceSummary (years, months)
  uk_fields: UKFields (right_to_work, notice_period, driving_licence, security_clearance)
  extraction_meta: ExtractionMetadata

ExtractionMetadata:
  provider_id, model_id, prompt_hash: str
  confidence: float, fallback_used: bool
  token_usage: int, cost_usd: float

ParsedJD:
  title, department, employment_type: str, locations: list[str]
  required: Requirements (skills, education_level, experience_years, certifications, other)
  preferred: Preferences (skills, education_level, nice_to_have)
  responsibilities: list[str]

MatchResult:
  skill_matches: list[SkillMatch], missing_required, missing_preferred: list[str]
  experience_match_score, education_match_score, overall_match_pct: float

SkillMatch:
  skill, match_type: str, confidence: float, cv_location, jd_requirement: str

ScoringInput:
  layout_report: LayoutReport, candidate: CandidateRecord
  match_result: MatchResult | None, market_context: MarketContext

ScoreReport:
  total_score: int (0-100), mode: Standalone | FullScore
  dimensions: DimensionBreakdown
  penalties: list[Penalty], binary_checks: list[BinaryCheck]
  recommendations: list[Recommendation], interpretation_band: str

DimensionBreakdown:
  parseability, section_completeness, keyword_alignment, consistency: DimensionScore

DimensionScore:
  name: str, score: int, max_score: int, sub_scores: list[SubScore]

BinaryCheck:
  name: str, passed: bool, severity: str, message: str

Recommendation:
  category, severity, message, fix_suggestion: str

# Operational models (per architecture §14–§15)
ValidationJob:
  job_id: UUID (idempotency key)
  status: queued | leased | processing | completed | failed | retrying | expired | deleted
  current_stage: triage | layout | extraction | matching | scoring | null
  blob_uri: str, market_profile: MarketProfile
  created_at, updated_at, completed_at: datetime
  retry_count: int, error: JobError | None, result: ScoreReport | None
  pipeline_version, model_id, prompt_hash, taxonomy_version: str
  stage_timings: dict[str, int], fallback_used: bool, cost_usd: float

JobArtifact:
  artifact_id: UUID, job_id: UUID
  artifact_type, blob_uri: str
  created_at, expires_at: datetime

AuditEvent:
  event_id: UUID, job_id: UUID | None
  event_type, actor: str, timestamp: datetime, details: str
```

---

## 0.3 — CI/CD Pipelines (GitHub Actions)

**Workflows:**

| Workflow | Trigger | Steps |
|----------|---------|-------|
| `ci.yml` | PR to `main` | Lint (ruff) → Type check (mypy) → Unit tests (pytest) → Coverage check (≥85%) → Build Docker image |
| `cd-dev.yml` | Push to `main` | Build → Push to ACR → Deploy to dev Container Apps → Smoke test |
| `cd-test.yml` | Manual dispatch | Pull from ACR → Deploy to test → Integration tests → Bake-off tests |
| `cd-prod.yml` | Manual dispatch + environment approval | Pull from ACR → Deploy to prod → Smoke test → Health check |

**CI Quality Gates:**
- `ruff check` + `ruff format --check` — zero violations
- `mypy --strict` — zero errors
- `pytest --cov=ats_checker --cov-fail-under=85` — unit tests pass with ≥85% coverage
- Docker image builds successfully
- No secrets in code (gitleaks or similar)

---

## 0.4 — Testing Infrastructure

**Test Categories & Markers:**

| Category | pytest Marker | Runs In CI | Description |
|----------|--------------|------------|-------------|
| Unit | `@pytest.mark.unit` | Always | Pure logic tests, mocked dependencies, fast |
| Integration | `@pytest.mark.integration` | On merge to main | Real Docling/Surya/LLM calls, database |
| Bake-off | `@pytest.mark.bakeoff` | Manual / cd-test | Corpus-level accuracy validation |
| Regression | `@pytest.mark.regression` | Always | Known-failure CVs that must keep passing |
| Slow | `@pytest.mark.slow` | Nightly | Performance benchmarks, GPU tests |
| Security | `@pytest.mark.security` | Always | Upload validation, MIME sniffing, redaction |
| Privacy | `@pytest.mark.privacy` | Always | Redaction correctness, deletion propagation |

**Fixture Strategy:**
- Synthetic CVs generated by LLM: 20 UK CVs (PDF + DOCX), 5 Europass, 5 edge cases (multi-column, scanned, tables)
- Synthetic JDs: 10 UK job postings across sectors
- Expected outputs: hand-verified CandidateRecord JSON per CV
- Stored in `backend/tests/fixtures/` — committed to repo

**Coverage Requirements:**
- Overall: ≥85%
- Pipeline stages (`pipeline/`): ≥90%
- Scoring engine (`scoring/`): ≥95% (critical business logic)
- Extractors (`extractors/`): ≥85%
- API routes (`api/`): ≥80%
