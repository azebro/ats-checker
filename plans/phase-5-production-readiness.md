# Phase 5: Production Readiness

[← Phase 4: Advanced Features](phase-4-advanced.md) | [Overview](00-overview.md)

---

> **Scope:** Address the highest-priority gaps identified in the rubber-duck review (12 April 2026) and progress audit. Items 1–5 below are implementation work; items deferred to Phase 6 are listed at the bottom.

---

## Sprint 5.1 — Pipeline Quality: SkillNormalizer Wiring (deferred #5)

**Goal:** Wire the existing `SkillNormalizer` into the processing pipeline so extracted skills are ESCO-normalized before matching, improving match accuracy.

**Deliverables:**
- Shared `ESCOIndex` instance injected into both `PipelineOrchestrator` and Stage 4 matchers (avoid duplicate indexes)
- `_normalize_skills()` helper in orchestrator, called between Stage 3 and Stage 4 on `CandidateRecord.skills`
- JD skill normalization in Stage 4 — normalize `ParsedJD.required_skills` and `ParsedJD.preferred_skills` before matching
- All matchers (`KeywordMatcher`, `FuzzyMatcher`, `SemanticMatcher`) updated to use `canonical_name` when `esco_uri` is present
- Normalization applied in both `run()` and `simulate()` paths (avoid behavior divergence)
- Unit tests: verify skills are normalized, verify JD skills are normalized, verify matchers use canonical names
- All existing tests updated if match types shift (e.g., fuzzy → exact due to normalization)

**Acceptance Criteria:**
- Skills with ESCO mappings have `esco_uri` and `canonical_name` populated after Stage 3
- JD skills are normalized to same canonical namespace
- Matching accuracy improves for synonym-heavy skill lists (e.g., "K8s" matches "Kubernetes" as exact, not fuzzy)
- All existing tests pass (may need assertion updates for stronger match types)

---

## Sprint 5.2 — Deployment Topology: CD/IaC Reconciliation (deferred #11)

**Goal:** Align CI/CD workflows with IaC so both API and Worker Container Apps are deployed correctly.

**Deliverables:**
- Dockerfile updated: shell entrypoint that `exec`s either `uvicorn` (default) or `python -m ats_checker.worker` when `WORKER_MODE=true`
- `backend/src/ats_checker/worker.py` — Service Bus queue listener skeleton with receive/complete/abandon/dead-letter handling. Initially logs received messages and calls orchestrator. Full async processing deferred until SQL persistence (Sprint 5.4) provides shared job state.
- `container-apps.bicep` updated: `WORKER_MODE=true` environment variable on worker container
- CD workflows (`cd-dev.yml`, `cd-test.yml`, `cd-prod.yml`) updated to deploy to both `ats-api-{env}` and `ats-worker-{env}` Container Apps
- ACR image repository naming aligned with IaC parameters (`ats-api` primary, imported as `ats-worker`)
- Worker container app scales 0→N based on Service Bus queue depth (already in IaC, just needs image deployed)

**Constraints:**
- Worker is a skeleton until Sprint 5.4 (SQL persistence) provides shared state — API continues to run pipeline inline for now
- Worker must handle graceful shutdown (SIGTERM) and message visibility timeout

**Acceptance Criteria:**
- `deploy.sh` and all CD workflows deploy both API and Worker images
- Worker container starts and connects to Service Bus (or logs warning if not configured)
- API container continues to work as before (no regression)

---

## Sprint 5.3 — Frontend Testing Infrastructure (deferred #23)

**Goal:** Add testing framework, initial test suite, and CI jobs for the Next.js frontend.

**Deliverables:**

### Testing Setup
- Install: Vitest, React Testing Library, @testing-library/user-event, @testing-library/jest-dom, jsdom, MSW (for hook/API tests)
- `vitest.config.ts` with jsdom environment, `@/*` path aliases, coverage provider (v8)
- ESLint setup with `eslint-config-next`
- Package.json scripts: `test`, `test:coverage`, `lint`
- Generate `package-lock.json` for reproducible CI builds

### Test Files (priority order)
1. `useValidation.test.ts` — polling state machine, exponential backoff, terminal states, error handling
2. `UploadForm.test.tsx` — file type/size validation, drag-drop, profile selection, form submission
3. `api.test.ts` — error handling, request formatting, timeout behavior
4. `ScoreGauge.test.tsx` — SVG rendering, color thresholds (green ≥75, amber ≥50, red <50)
5. `DimensionBreakdown.test.tsx` — dimension card rendering, sub-scores
6. `BinaryChecks.test.tsx` — severity grouping (critical/warning/info), pass/fail display
7. `GapAnalysis.test.tsx` — matched/missing skills, confidence display
8. `Recommendations.test.tsx` — category grouping, severity sorting
9. `ProfileSelector.test.tsx` — dropdown selection, disabled state
10. `results/[jobId]/page.test.tsx` — loading/error/success states, data export/delete flows

### CI Integration
- Add 3 jobs to `.github/workflows/ci.yml`: `frontend-lint`, `frontend-typecheck`, `frontend-test`
- Node 22 setup with npm cache
- Frontend jobs required for `build` job to proceed
- No hard coverage threshold initially — ratchet up after suite stabilises

**Acceptance Criteria:**
- `npm run lint`, `npm run typecheck`, `npm test` all pass locally
- CI runs frontend checks on every PR and push to main
- ≥30 frontend tests covering critical business logic (hooks, upload, API client)

---

## Sprint 5.4 — Persistent Job Storage: Azure SQL (replaces in-memory JobManager)

**Goal:** Replace the in-memory `JobManager` with Azure SQL persistence so jobs survive restarts and can be shared across API + Worker processes.

**Deliverables:**

### Schema
- `validation_jobs` table: UUID PK, status, current_stage, blob_uri, timestamps, retry_count, cost_usd, `rowversion` column for optimistic locking
- Complex nested types (`market_profile`, `result`, `error`, `stage_timings`) stored as `NVARCHAR(MAX)` with Pydantic JSON serialization
- `job_artifacts` table: FK to `validation_jobs`, artifact type, blob URI, expiry
- Indexes: `(status, created_at DESC)`, `(created_at DESC)`

### Implementation
- `backend/src/ats_checker/persistence/` package:
  - `database.py` — sync SQLAlchemy engine factory, session maker, Managed Identity token provider via `azure-identity`
  - `tables.py` — SQLAlchemy Core `Table` definitions (not ORM mapped classes)
  - `sql_job_manager.py` — `SQLJobManager` implementing `JobManager` interface
- **Sync SQLAlchemy Core** (not async) — well-trodden path with pyodbc + Azure SQL
- Pydantic ↔ SQL: `model_dump_json()` for writes, `model_validate_json()` for reads
- Concurrency: optimistic locking via `rowversion` column (SQL Server native)
- Factory in `api/app.py`: use `SQLJobManager` when `sql_server_fqdn` configured, else `JobManager` (in-memory fallback)

### Migrations
- Alembic setup in `backend/migrations/`
- Initial migration: create `validation_jobs` + `job_artifacts` tables

### Testing
- Interface-level tests with SQLite (verify contract compliance)
- Roundtrip tests: create → update → get verifies all Pydantic fields survive JSON serialization
- Concurrency tests: parallel updates detect version conflicts
- Integration tests (marked, require Azure SQL endpoint): real MSSQL behavior

**Acceptance Criteria:**
- `SQLJobManager` passes all existing `JobManager` tests (interface compatibility)
- Jobs survive process restart when SQL is configured
- In-memory fallback works when SQL is not configured (dev/local mode)
- All existing API tests pass with both backends

---

## Sprint 5.5 — Taxonomy Expansion: Full ESCO + UK SOC 2020

**Goal:** Replace bootstrap taxonomy data with official ESCO and UK SOC datasets. Expand crosswalk coverage.

**Deliverables:**

### Data Loading
- `TaxonomyLoader` class: loads from processed CSV files at startup, falls back to bootstrap if files missing
- ESCO data: parse official `skills_en.csv` download (preferred labels + alt labels, ~13,890 skills) → `ESCOIndex`
- UK SOC 2020: parse ONS classification CSV (~369 unit group occupations) → `UKSOCIndex`
- Processed CSVs committed to `backend/data/taxonomy/` (open data, versioned, with source hashes)
- One shared `ESCOIndex` instance per process (not per orchestrator/matcher)

### Crosswalk Expansion
- LLM-assisted generation to expand from 67 → ~369 SOC code mappings
- All LLM-generated mappings stored with `provenance: "llm-generated"`, `reviewer_status: "pending"`, model/prompt metadata
- LLM output treated as **candidate mappings only** — not promoted to `approved` without human review
- Crosswalk stored in `backend/data/taxonomy/crosswalk.csv`
- Confidence thresholds: `exact` ≥0.90, `close` 0.75–0.89, `related` 0.65–0.74

### Integration
- Settings: `taxonomy_data_dir` config option (default: `backend/data/taxonomy/`)
- Startup: `TaxonomyLoader` runs once, builds indexes, injects shared instance
- Pipeline uses loaded taxonomy transparently (same `ESCOIndex` / `UKSOCIndex` interfaces)

### Testing
- ESCO loader: parses real CSV subset fixture correctly
- SOC loader: handles all 9 major groups
- Crosswalk: confidence filtering, provenance tracking
- Performance: full dataset index build < 5 seconds
- Memory: ~13,890 skills fits comfortably in process memory (< 50MB estimated)

**Acceptance Criteria:**
- `ESCOIndex` contains ~13,890 skills (vs 120 bootstrap)
- `UKSOCIndex` contains ~369 occupations (vs 100 bootstrap)
- Crosswalk covers all 369 SOC unit groups with at least `related` confidence
- Startup time increase < 5 seconds
- All existing taxonomy and matching tests pass

---

## Sprint Dependencies

```
5.1 (SkillNormalizer) ──────────────────────────┐
5.2 (CD/IaC)         ──────────────────────┐    │
5.3 (Frontend Tests)                       │    │
                                           ▼    ▼
                                    5.4 (SQL)  5.5 (Taxonomy)
```

- 5.1, 5.2, 5.3 can start in parallel
- 5.4 benefits from 5.2 (stable deployment) but can develop independently
- 5.5 depends on 5.1 (normalizer wired) and benefits from full ESCO data

---

## Phase 5 Exit Criteria

- [ ] SkillNormalizer wired end-to-end: CV skills + JD skills normalized before matching
- [ ] CD workflows deploy both API and Worker Container Apps
- [ ] Worker container starts and connects to Service Bus
- [ ] Frontend has ≥30 tests, lint + typecheck + test in CI
- [ ] Jobs persist to Azure SQL (with in-memory fallback)
- [ ] ESCO index loaded from official data (~13,890 skills)
- [ ] UK SOC index loaded from official data (~369 occupations)
- [ ] Crosswalk expanded to cover all SOC unit groups
- [ ] All backend tests pass (≥308)
- [ ] No regressions in scoring accuracy

---

## Deferred to Phase 6 (Future)

The following items are explicitly **out of scope** for Phase 5:

| Item | Description | Rationale |
|------|-------------|-----------|
| **Auth layer for GDPR endpoints** (deferred #4) | Token-based or session auth for data export/delete | Security design decision; needs threat model |
| **IaC security hardening** (deferred #14, #15, #16) | Service Bus Premium, AI Search RBAC, GPU provisioning | Infrastructure cost + complexity; not blocking dev |
| **Multilingual LLM prompts** | Non-English extraction/scoring prompts | Requires translated prompt engineering + eval |
| **E2E tests (Playwright)** | Browser-based end-to-end test suite (~20 tests) | Needs stable frontend + backend integration first |
| **Load testing + performance benchmarks** | Response time/throughput under load | Needs production-like environment |
| **Full async queue processing** | API → Blob → ServiceBus → Worker → SQL pipeline | Needs SQL persistence + Blob integration (Sprint 5.4 enables this) |
| **Azure AI Search for taxonomy** | Move taxonomy from in-memory to search index | In-memory is fine for v1; search adds latency + cost |
| **Redis LLM cache** | Replace in-memory cache with distributed Redis | In-memory is fine for single-instance; Redis for multi-instance |
