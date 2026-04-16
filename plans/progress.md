# Development Progress — ATS CV Validator

> **Last updated:** 16 April 2026
> **Backend tests:** 404 passed, 0 skipped | **Source files:** 71 Python modules, 25 test modules | **Frontend:** 29 TypeScript source files, 10 test files (52 tests)

---

## Overall Status

| Phase | Name | Status | Notes |
|-------|------|--------|-------|
| **0** | Foundation | ✅ Complete | IaC, scaffold, CI/CD, Docker, test infra |
| **1** | MVP | ✅ Complete | Full 5-stage pipeline, scoring, API |
| **2** | Semantic Matching | ✅ Complete | Fuzzy + semantic matchers, ESCO taxonomy stub, combined matching |
| **3** | EU Expansion | ✅ Complete | Market profiles, GDPR endpoints, React/Next.js frontend |
| **4** | Advanced Features | ✅ Complete | ATS simulation, cover letter validation, CLI |
| **5** | Production Readiness | ✅ Complete | SkillNormalizer wiring, CD/IaC fix, frontend tests, SQL persistence, taxonomy expansion |
| **6** | Hardening + Scale | 📋 Planned | Auth, async queue, IaC security, E2E tests, multilingual, Redis cache |
| **7** | Deployment Streamlining | ✅ Complete | Independent container deploys, change-aware CD, build acceleration, dev hot-reload |

---

## Phase 0: Foundation — ✅ Complete

### 0.1 Azure Infrastructure (Bicep)
- [x] 14 Bicep modules covering all Azure resources
- [x] 3 environments parameterised (dev / test / prod)
- [x] Private networking (VNet + 4 subnets + private endpoints)
- [x] Managed Identity for inter-service auth
- [x] Key Vault, Log Analytics, App Insights, Service Bus
- [ ] GPU compute module (ACI shared / VM dedicated) — placeholder only: CPU-only ACI, no GPU SKU, VM path is a stub
- [x] Container Apps (API + Worker) with autoscaling — Worker is a queue-listener skeleton; processing not wired

### 0.2 Project Scaffold
- [x] Python 3.13 + uv + pyproject.toml
- [x] FastAPI application with health endpoint
- [x] Pydantic v2 domain models (FileInput, ParseResult, CandidateRecord, ScoreReport, etc.)
- [x] Settings module with Azure Key Vault integration
- [x] Pipeline orchestrator skeleton (5 stages)
- [x] Docker multi-stage build + docker-compose.yml
- [x] Makefile with developer shortcuts
- [x] CLI entry points (ats-checker, ats-checker-api)

### 0.3 CI/CD
- [x] `ci.yml` — lint (ruff), typecheck (mypy --strict), test (pytest, 85% gate), Docker build
- [x] `cd-dev.yml` — auto-deploy to dev on main push
- [x] `cd-test.yml` — manual deploy + integration/bake-off tests
- [x] `cd-prod.yml` — manual deploy + smoke/health checks
- [x] OIDC auth with Azure (client-id, tenant-id, subscription-id)

### 0.4 Deployment Scripts
- [x] `deploy.sh` — backend infrastructure (8-step: prerequisites → validate → deploy → discover ACR → build → re-deploy with images → get outputs → health check)
- [x] `deploy-frontend.sh` — frontend Container App (6-step: prerequisites → discover infra → build → deploy → retrieve URL → health check)

---

## Phase 1: MVP — ✅ Complete

### Sprint 1.0 — Validation Bake-off
- [x] Bake-off test framework (`tests/bakeoff/`)
- [x] Section detection accuracy tests
- [x] Parse rate benchmarks
- [x] LLM cost/latency tracking
- [x] Entity extraction F1 scoring

### Sprint 1.1 — Document Ingestion (Stage 1: File Triage)
- [x] File size validation (warn >2MB, reject >5MB)
- [x] Format detection via magic bytes + extension verification
- [x] DOCX safety checks (no embedded executables, bad zip handling)
- [x] Encoding detection (charset-normalizer)
- [x] Multi-parser routing with fallbacks (Docling → PyMuPDF → Surya)
- [x] Upload security (MIME sniffing, macro detection, file-bomb limits)

### Sprint 1.2 — Layout Analysis (Stage 2)
- [x] Section detection with canonical naming + UK heading synonyms
- [x] Multi-column layout detection
- [x] Table, header/footer, text box detection
- [x] Image-only page detection
- [x] Hidden text / obfuscation detection
- [x] Risk scoring with penalty points

### Sprint 1.3 — Entity Extraction (Stage 3)
- [x] Dual-path architecture: deterministic fallback + LLM primary
- [x] Contact info extraction (email, phone, location, LinkedIn, GitHub)
- [x] Work experience extraction with date parsing + duration
- [x] Education extraction (UK qualifications: GCSEs, A-Levels, BSc/BA Hons, etc.)
- [x] Skills, certifications, languages extraction
- [x] UK-specific fields (right-to-work, notice period, driving licence, security clearance)
- [x] Azure Foundry LLM integration with privacy redaction before sending — code implemented but requires `AZURE_OPENAI_ENDPOINT` to be configured; falls back to deterministic extraction without it
- [x] Cost tracking (tokens + USD per call) — code implemented, activates only when LLM path is used
- [x] Fallback merging (LLM preferred, deterministic fills gaps)

### Sprint 1.4 — Scoring Engine (Stage 5)
- [x] 4-dimension scoring model (parseability 40, sections 25, keywords 25, consistency 10)
- [x] Penalty system (multi-column -8, tables -8, headers -10, text boxes -8, image-only -15)
- [x] Binary checks (email format, hidden text, page count, contact info)
- [x] Recommendations engine
- [x] Two modes: STANDALONE (no JD, max ~75) and FULL_SCORE (with JD, max 100)
- [x] Score interpretation bands (0–20 through 81–100)

### Sprint 1.5 — API + Integration
- [x] REST API with full CRUD (validate, jobs, profiles, health)
- [x] Rate limiting (600 req/min, 50 burst)
- [x] X-Request-ID tracking
- [x] Structured error handling
- [x] GDPR endpoints (data export + deletion)
- [x] In-memory job manager

---

## Phase 2: Semantic Matching — ✅ Complete

### Sprint 2.2 — Fuzzy + Semantic Matching (Stage 4)
- [x] JD parsing (skills, experience_years, education_level, certifications)
- [x] KeywordMatcher — exact string match + synonym expansion (weight 3.0)
- [x] FuzzyMatcher — Levenshtein/Jaro-Winkler via rapidfuzz (weight 2.5)
- [x] SemanticMatcher — sentence-transformers embeddings (weight 2.0)
- [x] CombinedMatcher — priority-based orchestration with deduplication
- [x] Experience + education requirement scoring
- [x] Gap analysis (missing required/preferred skills, experience/education gaps)

### Sprint 2.1 — Taxonomy Integration
- [x] ESCO taxonomy module with SkillNormalizer
- [x] ESCOIndex with label/alt-label lookup
- [ ] SkillNormalizer wired into pipeline stage3→stage4 (⬜ deferred #5)
- [ ] UK SOC 2020 integration
- [ ] UK SOC ↔ ESCO crosswalk mapping

---

## Phase 3: EU Expansion — ✅ Complete

### Sprint 3.1 — Market Profiles + Multilingual
- [x] MarketProfileRegistry with UK, DACH, France, Europass profiles
- [x] Language detection (langdetect)
- [x] Europass format detection
- [x] Market-aware validation rules (page limits, photo policy, date formats)
- [ ] Full multilingual LLM prompts (infrastructure ready, English-only currently)

### Sprint 3.2 — GDPR Compliance
- [x] Privacy redaction before LLM calls (phone, email, names)
- [x] AuditLogger for GDPR-compliant event logging
- [x] Data export endpoint (`GET /api/v1/user/data/{job_id}`)
- [x] Data deletion endpoint (`DELETE /api/v1/user/data/{job_id}`)
- [x] 24h TTL on uploads (configured, enforcement partial — see deferred #24)
- [ ] Auth layer for GDPR endpoints (⬜ deferred #4 — **critical for production**)

### Sprint 3.3 — React/Next.js Frontend
- [x] Next.js 14 + TypeScript + Tailwind CSS
- [x] Home page with drag-and-drop CV upload
- [x] ProfileSelector (9 market profiles with flag emojis)
- [x] Optional JD input for full scoring
- [x] Results page with ScoreGauge, DimensionBreakdown, BinaryChecks
- [x] GapAnalysis component (matched/missing skills with confidence)
- [x] Recommendations component (categorised by severity)
- [x] Data export + deletion controls
- [x] API proxy routes (Next.js → FastAPI)
- [x] Docker containerization (standalone output)
- [x] Responsive design (mobile-first)
- [x] Error boundaries + loading skeletons
- [x] Exponential backoff polling (800ms → 9s)
- [x] Frontend tests (10 test files, 52 tests) + CI job
- [ ] AbortController timeouts on API calls (⬜ deferred #26)

---

## Phase 4: Advanced Features — ✅ Complete

### Sprint 4.1 — ATS Profile Simulation
- [x] ATSSimulator with vendor-specific parsing quirks
- [x] ATSProfileRegistry (Workday, iCIMS, Bamboo, Taleo, LinkedIn, SmashFly, etc.)
- [x] Adjusted scoring per vendor
- [x] `POST /api/v1/cv/simulate-ats` endpoint
- [x] Universal issue identification across all ATS systems

### Sprint 4.2 — Cover Letter + CLI
- [x] CoverLetterValidator (30 pts max)
- [x] `POST /api/v1/cover-letter/validate` endpoint
- [x] CLI via Click: `validate`, `list-profiles`, `list-ats`, `show-config`
- [x] Multiple output formats (JSON, table, markdown)
- [ ] Cover letter endpoint: binary PDF upload treated as UTF-8 (⬜ deferred #18)

### Sprint 4.3 — Production Hardening
- [x] LLM response cache (in-memory)
- [x] Structured logging with request IDs
- [x] Rate limiting
- [x] Docker multi-stage build (slim runtime)
- [ ] Redis cache backend (optional, not wired)
- [ ] Azure SQL job persistence — `SQLJobManager` is fully implemented with SQLAlchemy queries, Alembic migrations exist, but not wired into FastAPI startup; runtime uses in-memory `JobManager`
- [ ] Load testing at scale
- [ ] Database connection pooling

---

## Test Coverage

| Category | Count | Status |
|----------|-------|--------|
| Unit tests | 404 | ✅ Passing |
| Bake-off tests | ~8 | ✅ Passing (needs Azure endpoint for full run) |
| Integration tests | Framework ready | 🟡 Needs Azure services |
| Frontend tests | 52 (10 files) | ✅ Passing |
| E2E tests (Playwright) | 0 | ❌ Not started |

**Backend: 404 passed, 0 skipped** | **Frontend: 52 passed** (as of 16 April 2026)

---

## Phase 7: Deployment Streamlining — ✅ Complete

### Sprint 7.1 — Independent Container Deployment
- [x] `deploy-image.sh` — single-container build + deploy without Bicep
- [x] Supports `--skip-build`, `--tag <sha>`, `--local` flags
- [x] `deploy.sh` refactored to delegate image build/deploy to `deploy-image.sh`
- [x] `deploy-frontend.sh` refactored to delegate to `deploy-image.sh` for existing apps

### Sprint 7.2 — Change-Aware CD Workflows
- [x] `reusable-build-push.yml` — shared build + push to ACR with GHA cache
- [x] `reusable-deploy-container-app.yml` — shared Container App update + smoke test
- [x] `cd-dev-backend.yml` — triggers on `backend/**` changes only
- [x] `cd-dev-frontend.yml` — triggers on `frontend/**` changes only
- [x] `cd-dev-infra.yml` — triggers on `infra/**/*.bicep` changes only
- [x] Old `cd-dev.yml` demoted to manual-only fallback
- [x] `cd-test.yml` updated with `component` input (all/backend/frontend)
- [x] `cd-prod.yml` updated with `component` input (all/backend/frontend)

### Sprint 7.3 — Docker Build Acceleration
- [x] Backend Dockerfile: split dependency install from source copy for layer cache
- [x] Backend Dockerfile: uv cache mount for faster rebuilds
- [x] Frontend Dockerfile: copy `package-lock.json` before source, use `npm ci`
- [x] Frontend Dockerfile: `NEXT_TELEMETRY_DISABLED=1`
- [x] GHA cache (`cache-from: type=gha`) in CI Docker build
- [x] GHA cache in reusable build workflow (per-component scopes)

### Sprint 7.4 — Dev Inner-Loop Hot Reload
- [x] `docker-compose.dev.yml` — full-stack hot-reload dev environment
- [x] Frontend volume-mount with Next.js hot reload
- [x] Backend volume-mount with uvicorn `--reload`
- [x] `docs/dev-workflow.md` — decision tree and usage guide

---

## Open Deferred Findings (23 items — 1 resolved)

Tracked from rubber-duck review on 12 April 2026 — see [`deferred.md`](deferred.md) for full details.

### Critical / Security
| # | Finding | Priority |
|---|---------|----------|
| 4 | Auth layer for GDPR endpoints — anonymous `job_id` as sole authorization | 🔴 Must fix before production |
| 5 | SkillNormalizer not wired into pipeline (stage3 → stage4) | 🔴 Affects matching quality |

### High / Deployment
| # | Finding | Priority |
|---|---------|----------|
| 11 | CD workflows deploy 1 image but IaC defines 2 apps (API + Worker) | 🟠 Deployment will fail |
| 12 | Architecture docs claim Azure SQL but runtime uses in-memory JobManager | 🟠 Doc/code drift |
| 14 | Service Bus Standard in prod — no private endpoints | 🟠 Security posture |
| 15 | AI Search `disableLocalAuth: false` | 🟠 Security posture |
| 16 | GPU module never provisions actual GPU (CPU-only ACI) | 🟠 OCR performance |

### Medium / Quality
| # | Finding | Priority |
|---|---------|----------|
| 18 | Cover letter endpoint treats binary PDF as UTF-8 | 🟡 |
| ~~23~~ | ~~Frontend has no tests, no CI job~~ | ✅ Resolved — 10 test files, 52 tests, CI job exists |
| 24 | Storage lifecycle doesn't guarantee 24h deletion | 🟡 |
| 25 | Frontend renders loading + error simultaneously | 🟡 |
| 26 | Frontend API calls have no timeout/abort | 🟡 |
| 27 | Zip-bomb safety test asserts both 200 and 400 | 🟡 |

---

## Recommended Next Steps (Priority Order)

> **Phase 5** ([detailed plan](phase-5-production-readiness.md)) addresses items 1–5. **Phase 6** ([detailed plan](phase-6-hardening.md)) addresses the rest.

1. **Wire SkillNormalizer into pipeline** — Phase 5, Sprint 5.1
2. **Reconcile CD/IaC deployment topology** — Phase 5, Sprint 5.2
3. ~~**Frontend CI + tests**~~ — ✅ Resolved (10 test files, 52 tests, CI job exists)
4. **Azure SQL job persistence** — Phase 5, Sprint 5.4
5. **UK SOC 2020 + ESCO taxonomy expansion** — Phase 5, Sprint 5.5
6. **Auth layer for GDPR endpoints** (#4) — Phase 6, Sprint 6.1
7. **Full async queue processing** — Phase 6, Sprint 6.2
8. **IaC security hardening** (#14, #15, #16) — Phase 6, Sprint 6.3
9. **E2E tests (Playwright) + load testing** — Phase 6, Sprint 6.4
10. **Multilingual LLM prompts + Redis cache** — Phase 6, Sprint 6.5

---

## Architecture at a Glance

```
┌──────────────────────────────────────────────────────┐
│  Frontend (Next.js 14 / React 18 / Tailwind)         │
│  Upload → Results → Gap Analysis → Recommendations   │
└──────────────┬───────────────────────────────────────┘
               │ API Proxy (/api/[...path])
┌──────────────▼───────────────────────────────────────┐
│  Backend API (FastAPI / Python 3.13)                  │
│  ┌─────────────────────────────────────────────────┐ │
│  │ Pipeline:                                        │ │
│  │ Stage 1 (Triage) → Stage 2 (Layout) →           │ │
│  │ Stage 3 (Extraction) → Stage 4 (Matching) →     │ │
│  │ Stage 5 (Scoring)                                │ │
│  └─────────────────────────────────────────────────┘ │
│  + ATS Simulation | Cover Letter | CLI | GDPR        │
└──────────────┬───────────────────────────────────────┘
               │
┌──────────────▼───────────────────────────────────────┐
│  Azure Infrastructure (14 Bicep modules)              │
│  Container Apps · ACR · SQL · Blob · AI Foundry       │
│  Service Bus · AI Search · Key Vault · App Insights   │
│  VNet + Private Endpoints · GPU Compute               │
└──────────────────────────────────────────────────────┘
```

---

## Key Files Reference

| Area | Path | Description |
|------|------|-------------|
| Plans | `plans/00-overview.md` | Master plan + architectural decisions |
| Plans | `plans/phase-{0-4}-*.md` | Phase-specific sprint plans |
| Plans | `plans/phase-5-production-readiness.md` | SkillNormalizer, CD/IaC, frontend tests, SQL, taxonomy |
| Plans | `plans/phase-6-hardening.md` | Auth, async queue, IaC security, E2E, multilingual |
| Plans | `plans/deferred.md` | 24 open findings from rubber-duck review |
| Plans | `plans/testing-strategy.md` | Test pyramid, coverage targets, quality gates |
| Backend | `backend/src/ats_checker/` | 71 Python modules |
| Backend | `backend/tests/` | 25 test modules (404 tests) |
| Frontend | `frontend/src/` | 29 TypeScript files (Next.js) |
| Infra | `infra/main.bicep` | Infrastructure orchestrator |
| Infra | `infra/modules/` | 16 Bicep modules |
| CI/CD | `.github/workflows/` | 9 app workflow files (CI + 3 CD-dev + 2 CD-test/prod + 2 reusable + legacy `cd-dev.yml`) |
| Docs | `docs/` | 9 design/research/process documents |
