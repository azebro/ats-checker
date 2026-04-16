# ATS Checker — Backend

FastAPI backend for the ATS CV Validator. Implements the full 5-stage pipeline (triage → layout → entity extraction → JD matching → scoring), ATS profile simulation, cover letter validation, a CLI, and GDPR endpoints.

See the [top-level README](../README.md) for the project overview.

## Stack

- **Python 3.13** · **uv** package manager
- **FastAPI** · **Pydantic v2** · **SQLAlchemy 2** · **Alembic**
- **Docling**, **PyMuPDF4LLM**, **Surya** (OCR) for document ingestion
- **OpenAI / Azure AI Foundry** for LLM-based entity extraction (with deterministic fallback)
- **sentence-transformers** + **rapidfuzz** for semantic / fuzzy matching
- **pytest** (404 unit tests) · **Ruff** · **mypy --strict**
- **OpenTelemetry** + Azure Monitor

## Quick start

```bash
uv sync --dev
uv run uvicorn ats_checker.api.app:app --reload
# http://localhost:8000/docs
```

## Make targets

| Target | Action |
|--------|--------|
| `make setup` | `uv sync --dev` |
| `make dev` | Run FastAPI locally with `--reload` |
| `make test` / `make test-unit` | Unit tests (excludes `integration` marker) |
| `make test-integration` | Integration tests (requires Azure services) |
| `make lint` | `ruff check` + `ruff format --check` |
| `make format` | `ruff check --fix` + `ruff format` |
| `make typecheck` | `mypy src` (strict) |
| `make build` | Build the Python package |
| `make coverage` | Tests with coverage report |

## CLI

```bash
uv run ats-checker validate path/to/cv.pdf --jd path/to/jd.txt --format table
uv run ats-checker list-profiles
uv run ats-checker list-ats
uv run ats-checker show-config

# API entry point
uv run ats-checker-api
```

Output formats: `json`, `table`, `markdown`.

## Project layout

```
src/ats_checker/
├── api/              FastAPI app, routers, dependencies
├── cli/              Click CLI (validate, list-profiles, list-ats, show-config)
├── pipeline/         5-stage orchestrator + stage contracts
├── ingestion/        Stage 1 — file triage, format detection, safety checks
├── layout/           Stage 2 — section detection, column/table/header analysis
├── extraction/       Stage 3 — entity extraction (LLM + deterministic fallback)
├── matching/         Stage 4 — KeywordMatcher, FuzzyMatcher, SemanticMatcher, CombinedMatcher
├── scoring/          Stage 5 — weighted composite scoring + recommendations
├── ats_profiles/     ATSSimulator + vendor registry (Workday, iCIMS, Taleo, …)
├── cover_letter/     CoverLetterValidator (30 pts)
├── market_profiles/  UK, DACH, France, Europass, generic EU
├── taxonomy/         ESCO / UK SOC skill & occupation normalization
├── storage/          Azure Blob + SQL persistence (JobManager)
├── privacy/          Redaction + audit logging (GDPR)
├── telemetry/        OpenTelemetry + structured logging
└── config/           Settings (pydantic-settings) + Key Vault loader
```

## Key environment variables

Configured via `pydantic-settings`; secrets normally resolved from Azure Key Vault via Managed Identity.

| Variable | Purpose |
|----------|---------|
| `AZURE_OPENAI_ENDPOINT` | Enables LLM-based entity extraction (falls back to deterministic if unset) |
| `AZURE_OPENAI_DEPLOYMENT` | Model deployment name (e.g. `gpt-4o`) |
| `AZURE_KEY_VAULT_URI` | Key Vault for secrets |
| `AZURE_STORAGE_ACCOUNT` | Blob storage for uploads (24h TTL) |
| `AZURE_SERVICEBUS_NAMESPACE` | Async job queue |
| `SQL_CONNECTION_STRING` / `AZURE_SQL_*` | Job persistence |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | Telemetry |

See `src/ats_checker/config/settings.py` for the authoritative list.

## Testing

```bash
uv run pytest tests/unit/ -q                # 404 unit tests
uv run pytest tests/bakeoff/                # Section-detection / parse-rate bake-offs
uv run pytest -m integration                # Needs live Azure services
```

Coverage target: 85%. See [`../plans/testing-strategy.md`](../plans/testing-strategy.md).

## Docker

```bash
docker build -t ats-checker-api .
docker run -p 8000:8000 ats-checker-api
```

A multi-stage build produces a slim runtime image. For full-stack local hot reload use `docker-compose.dev.yml` in the repo root.

