# Copilot Instructions — ATS CV Validator

## Project State

This project has completed **Phases 0–5 and Phase 7**. The backend (Python/FastAPI), frontend (React/Next.js), infrastructure (Bicep), and CI/CD (GitHub Actions) are all in place with 404 backend unit tests and 52 frontend tests. Both backend and frontend are deployed to Azure Container Apps. Phases 6 (hardening) and 8 (telemetry) are planned.

### Build & Test Commands

```bash
# Backend
cd backend
uv sync                                    # Install dependencies
uv run pytest tests/unit/ -q               # Run unit tests
uv run ruff check src/                     # Lint
uv run mypy src/                           # Type check

# Frontend
cd frontend
npm install                                # Install dependencies
npm run build                              # Build
npm run dev                                # Dev server

# Deploy (from infra/)
cd infra
./deploy.sh dev                            # Backend: infra + build + deploy
./deploy.sh dev --skip-build               # Backend: deploy only (images exist)
./deploy-frontend.sh dev                   # Frontend: build + deploy to ACA
./deploy-frontend.sh dev --skip-build      # Frontend: deploy only (image exists)
```

## What This Project Is

A **candidate-side ATS CV validator** that checks CVs for ATS compatibility and aligns them to job postings, focused on the **UK and European markets**. It is NOT an employer-side screening tool (this distinction matters for EU AI Act classification).

## Architecture

The chosen approach is **Hybrid Compose** — use battle-tested open-source components for hard problems (parsing, OCR, taxonomy) and build custom logic only where market-specific differentiation is needed.

### Processing Pipeline

```
CV Upload → Format Triage → Layout Analysis → Text Extraction →
Section Detection → Entity Extraction → Normalization →
[If JD provided] → JD Parsing → Keyword Matching → Gap Analysis →
Scoring → Report Generation
```

### Technology Stack

| Layer | Tool | Notes |
|-------|------|-------|
| Document ingestion | **Docling** (MIT) | Primary parser for PDF/DOCX; handles layout, tables, reading order |
| OCR + layout | **Surya** (GPL-3.0) | Best-in-class OCR; GPU recommended |
| PDF columns | **PyMuPDF4LLM** (AGPL-3.0) | Multi-column PDF extraction |
| Entity extraction (primary) | **Cloud LLM API** (GPT/Claude) | Zero-training NER via structured output |
| Entity extraction (fallback) | Local BERT NER model | Offline fallback; provisional — needs UK corpus validation |
| Skills taxonomy | **ESCO** (CC BY 4.0) | Primary for skills + multilingual synonyms (28 languages) |
| Occupation taxonomy | **UK SOC 2020** | Primary for UK job-title/occupation normalization |
| JD matching (semantic) | **Resume Matcher** core (Apache-2.0) | Extract matching functions only, not the full app |
| JD matching (deterministic) | Custom + **rapidfuzz** (MIT) | Levenshtein/Jaro-Winkler + synonym expansion |
| Object storage | **Azure Blob Storage** | Uploaded CVs/JDs (24h TTL), OCR intermediates |
| API framework | **FastAPI** | |
| CLI framework | **Click** | |
| Cloud platform | **Azure** (Foundry + AI Services) | App Service or Container Apps for hosting |

### Scoring Model

Weighted composite score (0–100) per `docs/ats_process.md` §5.12:

- Parseability: 40 points
- Section Completeness: 25 points
- Keyword Alignment: 25 points (only when JD provided)
- Consistency: 10 points
- Penalties: up to −15 points

Two operating modes: **Standalone** (no JD required) and **Full Score** (with JD for keyword/skills gap analysis).

### UK SOC ↔ ESCO Crosswalk

No official crosswalk exists between UK SOC 2020 and ESCO. The project builds an approximate bidirectional mapping using LLM-assisted generation plus human review. Both taxonomies are maintained independently — ESCO for skills, UK SOC for occupations.

## UK/EU Market Conventions

These conventions **must** be respected in validation logic — do not apply US resume assumptions:

- **2-page CVs are normal** in the UK. Do not penalize. 3 pages acceptable for senior roles.
- **"Personal Statement"** / **"Key Skills"** are standard UK section headings — treat as first-class.
- **British English** is the default spelling/terminology.
- **No photo** — warn against photos in UK mode.
- **UK date formats** — prefer `Month YYYY`; accept `DD/MM/YYYY` but warn about international ambiguity.
- **UK qualifications to recognize**: GCSEs, A-Levels, BSc/BA (Hons), MSc/MA, PhD/DPhil, HNC, HND, BTECs, NVQ/RQF levels, City & Guilds, Apprenticeship levels 2–7, chartered statuses (MRICS, ACCA, CIPD, CEng, etc.)
- **UK-specific fields**: right-to-work/visa, notice period, driving licence (full/clean UK), security clearance (SC, DV, CTC, BPSS).
- **CEFR language levels** (A1–C2) are expected in European CVs.
- **Europass** — support parsing; recommend for EU/public-sector but note limitations for private-sector roles.
- **Country-specific photo norms vary**: discouraged in UK/Nordics, common in DACH/Southern Europe.

## Key Design Documents

All design decisions and technical details live in `docs/`:

| Document | What it covers |
|----------|---------------|
| `architecture.md` | System architecture, pipeline contracts, domain model, infrastructure, scoring, job lifecycle, failure model |
| `approach.md` | Architecture, tech stack, build approach decision, phased implementation plan, risk analysis |
| `ats_process.md` | Technical reference — ATS mechanics, parsing, scoring model (§5.12), section detection rules |
| `ats-technical-research.md` | How ATS systems work — parsing engines, ranking algorithms, vendor differences |
| `build-analysis.md` | Build vs fork vs hybrid trade-off analysis with per-component effort estimates |
| `opensource-tools-research.md` | Evaluation of open-source tools (Docling, Resume Matcher, ATS Screener, etc.) |
| `uk-eu-research.md` | UK/EU CV conventions, Europass, country profiles, EU AI Act implications |

## Implementation Phases

0. **Phase 0 (Foundation)**: IaC (Bicep), project scaffold (Python 3.13/uv/FastAPI), CI/CD (GitHub Actions), test infrastructure
1. **Phase 1 (MVP)**: CV validation + basic JD alignment — UK English only, cloud LLM NER, Docling parsing, deterministic keyword matching
2. **Phase 2**: Semantic matching + ESCO/UK SOC taxonomy integration
3. **Phase 3**: EU expansion — multilingual support, country-specific market profiles, Europass, GDPR, React/Next.js frontend
4. **Phase 4**: Advanced features — ATS profile simulation, cover letter validation, CLI, production hardening

## Conventions

- **Modular pipeline design** — each stage has clear interface contracts; components are independently testable and swappable.
- **Cloud-first, local-fallback** — cloud LLM APIs are primary for NER/parsing; local models serve as offline fallback.
- **GPL/AGPL licenses are acceptable** — tools are selected on quality, not license restrictions.
- Abstract cloud LLM calls behind **capability-based interfaces** (`StructuredExtractor[T]`, `JDParser`, `ExplanationGenerator`) to avoid vendor lock-in.
