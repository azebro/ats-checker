# ATS Checker — Backend

Python/FastAPI API, CLI and five-stage CV pipeline. Start with the [repository README](../README.md), especially its privacy, hosted-use and crosswalk limitations.

## Setup and commands

Requires Python 3.13+ and [uv](https://docs.astral.sh/uv/). Run from `backend/`:

```bash
uv sync --dev
uv run uvicorn ats_checker.api.app:app --reload  # http://localhost:8000/docs
uv run ats-checker validate path/to/cv.pdf --jd path/to/jd.txt --format table
uv run ats-checker list-profiles
uv run ats-checker list-ats
uv run ats-checker show-config
```

The CLI also supports JSON and Markdown output. `uv run ats-checker-api` starts the API. See `uv run ats-checker --help` and `uv run ats-checker validate --help` for options. PDF/DOCX CV uploads are limited to 5 MB; JD text is limited to 50,000 characters.

Validation and simulation responses return an `access_token` once. Send it as
`Authorization: Bearer <access_token>` for job status, deletion, export and
retention endpoints; treat it as a secret. Lost tokens cannot be recovered.
If processing fails before a token is returned, the API attempts to delete the
job and its local audit events; cleanup failures are logged and retried by
normal retention cleanup.
For SQL-backed deployments, run `uv run alembic upgrade head` with the SQL
connection settings and appropriate migration permissions before starting the
API. The container also includes the migration files. Existing jobs without
tokens become inaccessible through the API and are removed by normal
retention cleanup.

New SQL Server migration version tables use `VARCHAR(64)` because the original
revision ID exceeds Alembic's default `VARCHAR(32)`. Existing version tables
are not altered automatically; have a database administrator verify that
`alembic_version.version_num` is wide enough before applying migrations.
SQL Server and Azure SQL execution of these migrations remains unverified.

```bash
uv run pytest tests/unit/ -q
uv run pytest tests/bakeoff/
uv run ruff check src/
uv run mypy src/
```

`make test-integration` selects tests marked `integration`; check their individual requirements before running. `make lint` includes Ruff formatting checks; `make build` builds a Docker image, not a Python package. Surya OCR is an optional dependency (`gpu` extra); availability and runtime requirements vary.

## Configuration

Settings are defined in [`src/ats_checker/core/config.py`](src/ats_checker/core/config.py), with `.env` read from the working directory. Examples below are environment variable names, not a guarantee that every provisioned service is used by every execution path.

| Variable | Purpose |
|----------|---------|
| `ENVIRONMENT`, `API_HOST`, `API_PORT`, `LOG_LEVEL` | API runtime settings |
| `ALLOWED_ORIGINS` | JSON array of CORS origins outside development; development allows all origins |
| `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_DEPLOYMENT` | Azure OpenAI endpoint and deployment; cloud calls use Azure credentials and extraction can fall back to deterministic processing |
| `AZURE_OPENAI_API_VERSION` | Azure OpenAI API version used by the extractor |
| `SQL_SERVER_FQDN`, `SQL_DATABASE_NAME` | Azure SQL job manager; absent or failed SQL connection falls back to in-memory jobs |
| `STORAGE_ACCOUNT_NAME`, `BLOB_CONTAINER_NAME` | Storage resource settings |
| `SERVICE_BUS_CONNECTION_STRING`, `SERVICE_BUS_NAMESPACE`, `SERVICE_BUS_QUEUE` | Service Bus settings; the worker listener requires the connection string |
| `KEY_VAULT_URL`, `AI_SEARCH_ENDPOINT` | Azure resource settings |
| `APP_INSIGHTS_CONNECTION_STRING` | Enables Azure Monitor configuration when initialisation succeeds |
| `TAXONOMY_DATA_DIR` | Optional directory of taxonomy CSVs; unset uses bundled ESCO and SOC snapshots and the experimental crosswalk |

The validation endpoint executes the pipeline in the API request, not via the worker. The worker currently receives/completes messages but does not process CVs. Do not assume a distributed queue or durable processing. Job records, associated artifact records and in-process audit events are eligible for deletion 24 hours after creation; the API cleans up at startup and approximately every minute while running, retrying failures. Other API processes clean up their own audit events on their next pass. This does not delete blobs, custom caches, backups, logs or provider data, and no cleanup runs while the API is stopped. Deletion does not cancel in-flight processing. The default LLM extractor does not cache responses; applications that inject a cache must manage its deletion separately. Deletion/export coverage and hosted-use safeguards need further work before hosting sensitive data. Cloud CV redaction is pattern-based and JD text may be sent to the provider without that redaction.

## Source layout

- `src/ats_checker/api/`: FastAPI app and middleware.
- `src/ats_checker/pipeline/`: orchestrator, stages and in-memory jobs.
- `src/ats_checker/parsers/`, `extractors/`, `llm/`, `matchers/`, `scoring/`: processing components.
- `src/ats_checker/core/`: settings, models, privacy, audit and data management.
- `src/ats_checker/persistence/`: SQL job manager and tables.
- `src/ats_checker/taxonomy/`: ESCO/UK SOC lookup and experimental crosswalk; see the [root limitations](../README.md#current-limitations-and-privacy).
- `src/ats_checker/cli.py`, `worker.py`: CLI and worker entry points.

`docker build -t ats-checker-api .` builds the backend image from this directory. Deployment settings and external services must be configured separately.
