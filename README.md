# ATS CV Validator

> Candidate-side ATS compatibility checker and JD-alignment tool — focused on the **UK and European markets**.

[![CI](https://github.com/azebro/ats-checker/actions/workflows/ci.yml/badge.svg)](https://github.com/azebro/ats-checker/actions/workflows/ci.yml)

The ATS CV Validator analyses a CV for Applicant Tracking System (ATS) compatibility and, when a job description is provided, produces a skills-gap analysis and alignment score. It is **not** an employer-side screening tool — this distinction is deliberate for EU AI Act classification.

---

## What it does

- **Standalone mode** — parseability, structural completeness, formatting risk, and UK/EU-convention checks without a JD (max score ~75).
- **Full-score mode** — adds keyword matching, fuzzy + semantic alignment, and gap analysis against a provided JD (max score 100).
- **ATS profile simulation** — replays vendor-specific parsing quirks (Workday, iCIMS, Taleo, LinkedIn, BambooHR, SmashFly, …).
- **Cover letter validation** — optional 30-point scorer for accompanying cover letters.
- **Market profiles** — UK, DACH, France, Europass, plus generic EU fallbacks with language detection.
- **GDPR endpoints** — per-job data export and deletion, privacy redaction before LLM calls.
- **CLI and REST API** — both interfaces share the same pipeline.

See [`docs/approach.md`](docs/approach.md) for the full product scope and [`docs/architecture.md`](docs/architecture.md) for the system design.

---

## Architecture at a glance

```
┌──────────────────────────────────────────────────────┐
│  Frontend (Next.js 14 · React 18 · Tailwind)         │
│  Upload → Results → Gap analysis → Recommendations   │
└──────────────┬───────────────────────────────────────┘
               │ Next.js API proxy (/api/[...path])
┌──────────────▼───────────────────────────────────────┐
│  Backend API (FastAPI · Python 3.13)                  │
│   Pipeline:                                           │
│    1. File Triage    → 2. Layout Analysis            │
│    3. Entity Extract → 4. JD Matching                │
│    5. Scoring                                         │
│   + ATS Simulation · Cover Letter · CLI · GDPR        │
└──────────────┬───────────────────────────────────────┘
               │
┌──────────────▼───────────────────────────────────────┐
│  Azure (14 Bicep modules)                             │
│  Container Apps · ACR · SQL · Blob · AI Foundry       │
│  Service Bus · AI Search · Key Vault · App Insights   │
│  VNet + Private Endpoints · GPU Compute               │
└──────────────────────────────────────────────────────┘
```

**Scoring weights** (per [`docs/ats_process.md`](docs/ats_process.md) §5.12):

| Dimension | Weight |
|-----------|-------:|
| Parseability | 40 |
| Section completeness | 25 |
| Keyword alignment (JD only) | 25 |
| Consistency | 10 |
| Penalties | up to −15 |

---

## Repository layout

```
ats-checker/
├── backend/               Python 3.13 · FastAPI · uv · pytest  (see backend/README.md)
├── frontend/              Next.js 14 · React 18 · Tailwind · Vitest  (see frontend/README.md)
├── infra/                 Bicep IaC + deployment scripts  (see infra/README.md)
├── docs/                  Design, research and process docs
├── plans/                 Phase/sprint implementation plans + progress tracker
├── docker-compose.dev.yml Full-stack hot-reload dev environment
└── .github/workflows/     CI + component-aware CD
```

---

## Quick start

### Option A — local hot-reload (recommended for development)

```bash
docker compose -f docker-compose.dev.yml up --build
```

Brings up frontend (http://localhost:3000), backend API (http://localhost:8000), SQL Server, and Azurite. Source directories are volume-mounted for instant reload. See [`docs/dev-workflow.md`](docs/dev-workflow.md).

### Option B — backend only

```bash
cd backend
uv sync --dev
uv run uvicorn ats_checker.api.app:app --reload
# OpenAPI docs: http://localhost:8000/docs
```

### Option C — frontend only (against a deployed backend)

```bash
cd frontend
npm install
echo "NEXT_PUBLIC_API_URL=https://<your-api>.azurecontainerapps.io" > .env.local
npm run dev
```

### CLI

```bash
cd backend
uv run ats-checker validate path/to/cv.pdf --jd path/to/jd.txt --format table
uv run ats-checker list-profiles
uv run ats-checker list-ats
```

---

## Testing & quality gates

| Layer | Tool | Count | Command |
|-------|------|------:|---------|
| Backend unit | pytest | **404** | `cd backend && uv run pytest tests/unit/ -q` |
| Frontend | Vitest + Testing Library | **52** (10 files) | `cd frontend && npm test` |
| Lint (backend) | Ruff | — | `cd backend && uv run ruff check .` |
| Type check (backend) | mypy --strict | — | `cd backend && uv run mypy src` |
| Type check (frontend) | tsc --noEmit | — | `cd frontend && npm run typecheck` |
| Bake-off | pytest (`tests/bakeoff/`) | ~8 | `cd backend && uv run pytest tests/bakeoff/` |

CI (`.github/workflows/ci.yml`) runs lint, type-check, tests, and Docker build on every push/PR. See [`plans/testing-strategy.md`](plans/testing-strategy.md) for the test pyramid and coverage targets.

---

## Deployment

Component-aware deploys — change only what you need:

```bash
cd infra

# Full environment (infra + images)
./deploy.sh dev

# Infra only (images already in ACR)
./deploy.sh dev --skip-build

# Single container (no Bicep)
./deploy-image.sh dev api          # or: frontend | worker
./deploy-image.sh dev frontend --skip-build
./deploy-image.sh dev api --tag abc1234
```

GitHub Actions deploys automatically to **dev** on push to `main`, using path-filtered workflows:

| Workflow | Trigger |
|----------|---------|
| `cd-dev-backend.yml` | `backend/**` changes |
| `cd-dev-frontend.yml` | `frontend/**` changes |
| `cd-dev-infra.yml` | `infra/**/*.bicep` changes |

`cd-test.yml` and `cd-prod.yml` are manual (`workflow_dispatch`) with a `component` input (`all` / `backend` / `frontend`). Full details in [`docs/deployment-guide.md`](docs/deployment-guide.md) and [`docs/dev-workflow.md`](docs/dev-workflow.md).

---

## Technology stack

| Layer | Tool | Why |
|-------|------|-----|
| Document ingestion | Docling | Primary parser for PDF/DOCX — layout, tables, reading order |
| OCR + layout | Surya | Best-in-class OCR for scanned CVs (GPU recommended) |
| PDF columns | PyMuPDF4LLM | Robust multi-column extraction |
| Entity extraction | Azure AI Foundry (GPT / Claude) | Zero-training NER via structured output; deterministic fallback |
| Skills taxonomy | ESCO (CC BY 4.0) | 13,890 skills · 28 languages |
| Occupation taxonomy | UK SOC 2020 | UK-specific occupation normalisation |
| JD matching | Custom + rapidfuzz + sentence-transformers | Exact + fuzzy + semantic, priority-merged |
| API | FastAPI | Python 3.13 |
| Frontend | Next.js 14 + React 18 + Tailwind | Standalone Docker output |
| Cloud | Azure Container Apps | API · Worker · Frontend |

See [`docs/opensource-tools-research.md`](docs/opensource-tools-research.md) for the full tool evaluation and [`docs/build-analysis.md`](docs/build-analysis.md) for the build-vs-buy trade-off.

---

## UK/EU conventions respected by the validator

- 2-page CVs are the UK norm — **not** penalised (3 pages acceptable for senior roles).
- "Personal Statement" / "Key Skills" treated as first-class section headings.
- British English default; UK date format `Month YYYY` preferred.
- No photo in UK mode (anti-discrimination alignment); country-specific norms for DACH / Southern Europe.
- UK qualifications recognised: GCSEs, A-Levels, BSc/BA (Hons), MSc/MA, PhD/DPhil, HNC, HND, BTECs, NVQ/RQF, City & Guilds, Apprenticeship levels 2–7, chartered statuses (MRICS, ACCA, CIPD, CEng, …).
- UK-specific extraction: right-to-work / visa, notice period, driving licence, security clearance (SC, DV, CTC, BPSS).
- CEFR language levels (A1–C2), Europass parsing support.

Details in [`docs/uk-eu-research.md`](docs/uk-eu-research.md).

---

## Documentation

| Audience | Start here |
|----------|-----------|
| New contributor | This README → [`backend/README.md`](backend/README.md) / [`frontend/README.md`](frontend/README.md) / [`infra/README.md`](infra/README.md) |
| Product / scope | [`docs/approach.md`](docs/approach.md) |
| Architecture | [`docs/architecture.md`](docs/architecture.md) |
| Scoring mechanics | [`docs/ats_process.md`](docs/ats_process.md) |
| ATS vendor research | [`docs/ats-technical-research.md`](docs/ats-technical-research.md) |
| Build-vs-buy analysis | [`docs/build-analysis.md`](docs/build-analysis.md) |
| Tool evaluation | [`docs/opensource-tools-research.md`](docs/opensource-tools-research.md) |
| UK/EU market research | [`docs/uk-eu-research.md`](docs/uk-eu-research.md) |
| Deployment | [`docs/deployment-guide.md`](docs/deployment-guide.md) |
| Dev workflow | [`docs/dev-workflow.md`](docs/dev-workflow.md) |
| Progress tracker | [`plans/progress.md`](plans/progress.md) |
| Implementation phases | [`plans/00-overview.md`](plans/00-overview.md) |

---

## Project status

Phases 0 – 5 and Phase 7 are complete. Phase 6 (hardening, auth, async queue, IaC security, E2E, multilingual) and Phase 8 (telemetry) are planned. See [`plans/progress.md`](plans/progress.md) for the current tracker.

---

## License

No license has been published yet. All rights reserved unless a `LICENSE` file is added to the repository root.
