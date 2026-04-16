# ATS CV Validator — Implementation Plan

> **Status:** Draft — rubber-duck reviewed (GPT-5.4), findings incorporated
> **Approach:** Hybrid Compose (per `docs/approach.md` §7)
> **Repository:** Monorepo (backend + IaC + frontend)

## Plan Documents

| Document | Content |
|----------|---------|
| [Phase 0: Foundation](phase-0-foundation.md) | IaC (Bicep), project scaffold, CI/CD, testing infrastructure |
| [Phase 1: MVP](phase-1-mvp.md) | Bake-off, document ingestion, layout/section detection, entity extraction, scoring, API |
| [Phase 2: Semantic Matching](phase-2-semantic.md) | ESCO/UK SOC taxonomy, fuzzy+semantic matching, advanced scoring |
| [Phase 3: EU Expansion](phase-3-eu-expansion.md) | Market profiles, multilingual, GDPR, React/Next.js frontend |
| [Phase 4: Advanced Features](phase-4-advanced.md) | ATS simulation, cover letter, CLI, production hardening |
| [Phase 5: Production Readiness](phase-5-production-readiness.md) | SkillNormalizer wiring, CD/IaC fix, frontend tests, SQL persistence, taxonomy expansion |
| [Phase 6: Hardening + Scale](phase-6-hardening.md) | Auth, async queue, IaC security, E2E tests, multilingual, Redis cache |
| [Phase 7: Deployment Streamlining](phase-7-deployment-streamlining.md) | Independent container deploys, change-aware CD, build acceleration, dev hot-reload |
| [Phase 8: Telemetry & Observability](phase-8-telemetry-observability.md) | End-to-end OTel instrumentation, structured logging, distributed tracing, custom metrics, alerts, dashboards |
| [Testing Strategy](testing-strategy.md) | Test pyramid, coverage targets, eval quality gates, commands |
| [Progress Tracker](progress.md) | Current development status, deferred findings, next steps |

---

## Decisions Register

| # | Decision | Choice |
|---|----------|--------|
| 1 | IaC Tool | **Bicep** |
| 2 | Azure Hosting | **Azure Container Apps** |
| 3 | GPU Strategy | **Separate GPU container/VM for OCR** (Surya, local NER fallback) |
| 4 | Environment Strategy | **Logical parity** (same modules/config shape; smaller SKUs + shared GPU in dev/test) |
| 5 | CI/CD | **GitHub Actions** |
| 6 | Container Registry | **Azure Container Registry (ACR)** |
| 7 | Database | **Azure SQL Database** |
| 8 | Frontend | **React/Next.js** |
| 9 | Python Version | **3.13** |
| 10 | Package Manager | **uv** |
| 11 | Testing Framework | **pytest** (85% coverage target) |
| 12 | Primary LLM Provider | **Azure AI Foundry** (multi-model) |
| 13 | Phase Structure | **Phase 0** (IaC + scaffold + CI/CD) → Phases 1–4 |
| 14 | Observability | **Azure Monitor + Application Insights** |
| 15 | GDPR Features | **Minimum privacy baseline in Phase 0/1** (redaction before LLM, ephemeral default, delete hooks); full GDPR in Phase 3 |
| 16 | MVP Interface | **API-first** (FastAPI); CLI wraps API later |
| 17 | Validation Bake-off | **First sprint of Phase 1** |
| 18 | Eval Dataset | **Synthetic first**, crowdsource real CVs in Phase 2 |

---

## Repository Structure

```
ats-checker/
├── .github/
│   ├── workflows/                      # GitHub Actions CI/CD
│   │   ├── ci.yml                      # Lint, test, build on PR
│   │   ├── cd-dev-backend.yml          # Deploy backend on `backend/**` changes
│   │   ├── cd-dev-frontend.yml         # Deploy frontend on `frontend/**` changes
│   │   ├── cd-dev-infra.yml            # Deploy infra on `infra/**/*.bicep` changes
│   │   ├── cd-dev.yml                  # Legacy full-dev deploy (manual fallback)
│   │   ├── cd-test.yml                 # Deploy to test (manual, component input)
│   │   ├── cd-prod.yml                 # Deploy to prod (manual, component input + approval)
│   │   ├── reusable-build-push.yml     # Shared ACR build + GHA cache
│   │   └── reusable-deploy-container-app.yml  # Shared Container App update + smoke test
│   └── copilot-instructions.md
├── docs/                       # Design documents (existing)
├── plans/                      # Implementation plans (this directory)
├── infra/                      # Bicep IaC
│   ├── main.bicep              # Orchestrator — deploys all modules
│   ├── parameters/
│   │   ├── dev.bicepparam
│   │   ├── test.bicepparam
│   │   └── prod.bicepparam
│   └── modules/
│       ├── container-apps.bicep
│       ├── container-registry.bicep
│       ├── sql-database.bicep
│       ├── storage-account.bicep      # Blob Storage for uploads + OCR intermediates
│       ├── ai-foundry.bicep
│       ├── ai-search.bicep         # ESCO/SOC taxonomy search index
│       ├── gpu-compute.bicep       # GPU VM/container for OCR
│       ├── service-bus.bicep       # Async job queue
│       ├── key-vault.bicep
│       ├── app-insights.bicep
│       ├── log-analytics.bicep
│       ├── networking.bicep        # VNet, private endpoints
│       └── managed-identity.bicep
├── backend/
│   ├── pyproject.toml          # uv project config
│   ├── uv.lock
│   ├── src/
│   │   └── ats_checker/
│   │       ├── __init__.py
│   │       ├── api/                # FastAPI application
│   │       │   ├── app.py
│   │       │   ├── routes/
│   │       │   ├── middleware/
│   │       │   └── dependencies.py
│   │       ├── core/               # Shared config, settings, errors
│   │       │   ├── config.py
│   │       │   ├── errors.py
│   │       │   ├── models.py       # Pydantic domain models
│   │       │   └── privacy.py      # Redaction pipeline
│   │       ├── pipeline/           # Processing pipeline stages
│   │       │   ├── __init__.py
│   │       │   ├── orchestrator.py # Pipeline coordinator
│   │       │   ├── jobs.py         # Async job management (Service Bus + SQL)
│   │       │   ├── stage1_triage.py
│   │       │   ├── stage2_layout.py
│   │       │   ├── stage3_extraction.py
│   │       │   ├── stage4_matching.py
│   │       │   └── stage5_scoring.py
│   │       ├── parsers/            # Document parsing adapters
│   │       │   ├── docling_adapter.py
│   │       │   ├── surya_adapter.py
│   │       │   ├── pymupdf_adapter.py
│   │       │   └── base.py
│   │       ├── extractors/         # Entity extraction
│   │       │   ├── llm_extractor.py    # Cloud LLM NER (primary)
│   │       │   ├── bert_extractor.py   # Local BERT NER (fallback)
│   │       │   ├── contact_extractor.py
│   │       │   ├── date_extractor.py
│   │       │   ├── education_extractor.py
│   │       │   ├── section_detector.py
│   │       │   └── base.py
│   │       ├── matchers/           # JD matching
│   │       │   ├── keyword_matcher.py
│   │       │   ├── fuzzy_matcher.py
│   │       │   ├── semantic_matcher.py
│   │       │   └── base.py
│   │       ├── taxonomy/           # ESCO + UK SOC
│   │       │   ├── esco_index.py
│   │       │   ├── uk_soc.py
│   │       │   ├── crosswalk.py
│   │       │   └── normalizer.py
│   │       ├── scoring/            # Scoring engine
│   │       │   ├── engine.py
│   │       │   ├── dimensions.py
│   │       │   ├── penalties.py
│   │       │   └── report.py
│   │       ├── llm/                # LLM capability abstractions
│   │       │   ├── structured_extractor.py  # StructuredExtractor[T] interface
│   │       │   ├── jd_parser.py             # JDParser interface
│   │       │   ├── explanation_generator.py # ExplanationGenerator interface
│   │       │   ├── azure_foundry.py
│   │       │   ├── openai.py
│   │       │   └── anthropic.py
│   │       └── cli/                # Click CLI (Phase 4)
│   │           └── main.py
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── fixtures/               # Test CVs, JDs, expected outputs
│   │   │   ├── cvs/
│   │   │   ├── jds/
│   │   │   └── expected/
│   │   ├── unit/
│   │   ├── integration/
│   │   ├── bakeoff/
│   │   └── regression/
│   └── Dockerfile
├── frontend/                   # React/Next.js (Phase 3)
│   ├── package.json
│   ├── next.config.js
│   ├── src/
│   ├── tests/
│   └── Dockerfile
├── docker-compose.yml          # Local development
├── docker-compose.gpu.yml      # GPU dev (Surya/OCR)
└── Makefile                    # Developer shortcuts
```

---

## Risk Mitigations

| Risk | Mitigation | Phase |
|------|-----------|-------|
| Docling/Surya underperform on UK CVs | Bake-off gate in Sprint 1.0; fallback tools identified | 1 |
| Cloud LLM extraction quality varies | Structured output mode; evaluation suite; local NER fallback | 1 |
| ESCO ↔ UK SOC crosswalk gaps | LLM-assisted generation + human review; both taxonomies independent | 2 |
| Multi-tool integration complexity | Adapter pattern per tool; clear interface contracts; integration tests | 1–2 |
| GPU container cost in non-prod | Shared on-demand ACI in dev/test; auto-scaling to zero when idle | 0 |
| Azure AI Foundry rate limits | Request queuing; retry with backoff; local model fallback | 1 |
| Test data scarcity for UK CVs | Synthetic generation first; crowdsource real CVs in Phase 2 | 1–2 |
| Frontend-backend contract drift | OpenAPI spec as source of truth; generated TypeScript client | 3 |
| CI/CD accessing private endpoints | Azure-managed runners with VNet integration or controlled public ingress | 0 |

---

## Rubber-Duck Review Findings (GPT-5.4)

14 findings were raised. All adopted:

| # | Finding | Action Taken |
|---|---------|-------------|
| 1 | GDPR deferred too late — LLM calls start Phase 1 | ✅ Moved minimum privacy baseline to Phase 0/1: redaction before LLM, ephemeral default, delete hooks, processor inventory, audit logging |
| 2 | Full parity is wasteful (GPU in all envs) | ✅ Changed to logical parity: same modules, smaller SKUs + shared GPU in dev/test |
| 3 | Private networking + GitHub Actions runners | ✅ Added CI/CD networking decision: Azure-managed runners with VNet integration or controlled public ingress |
| 4 | Azure SQL insufficient for taxonomy search | ✅ Added Azure AI Search for ESCO/SOC taxonomy indexing; SQL for transactional data |
| 5 | Async processing missing from early phases | ✅ Added Service Bus queue, job status API, idempotency keys to Phase 0 scaffold |
| 6 | Bake-off corpus weaker than docs require | ✅ Expanded corpus: added agency/public-sector CVs (Bullhorn, Trac, Oleeo), per-format thresholds, cost/latency criteria |
| 7 | ATS simulation missing Oleeo | ✅ Added Oleeo to first vendor tranche |
| 8 | Coverage targets vs eval quality | ✅ Added eval quality gates in testing strategy |
| 9 | No privacy/security test plan | ✅ Added security tests to Phase 0/1: MIME sniffing, redaction, deletion, macros, file-bombs |
| 10 | No provider contract testing | ✅ Added LLM provider contract tests: frozen schema, cross-model verification |
| 11 | Scoring model ahead of data model | ✅ Labelled MVP score as "preliminary" for keyword dimension; full scoring in Phase 2 |
| 12 | UK-specific extraction scope larger | ✅ Added right-to-work, notice period, driving licence, security clearance to Phase 1 |
| 13 | NER fallback risky | ✅ Marked as benchmark-only in bake-off; not deeply integrated until validated |
| 14 | Bake-off design too weak | ✅ Strengthened: per-format thresholds, failure taxonomy, cost/latency targets, rollback criteria |
