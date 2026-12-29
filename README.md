# ATS CV Validator

A candidate-side CV compatibility checker with optional job-description (JD) matching, focused on UK and European CV conventions. Results are indicative, not a prediction of a particular employer's ATS or a guarantee of interview success. Vendor simulations model selected assumptions, not vendor implementations. This project is not an employer-side screening tool; its intended use does not by itself establish regulatory classification or compliance.

## Current limitations and privacy

**Do not expose an unprotected instance to the internet or use real CVs for evaluation without assessing the risks.** Each new job has a bearer token required to access or delete it; anyone holding that token has access. There are no user accounts or recovery if a token is lost. Tokens in the web interface are kept in browser session storage, so results are unavailable in another browser session. Its in-memory, per-process rate limiter is not a substitute for network protections and abuse controls. Development CORS permits all origins. Apply appropriate operational safeguards before hosted use.

CVs, job descriptions and results can contain sensitive personal data. When Azure OpenAI is configured, CV text is passed through pattern-based redaction before LLM extraction, but this is not complete anonymisation; the JD parser can send JD text to the provider. LLM response caching is disabled by default; repeated analyses may take longer and cost more. Review provider terms, logging, caches, data flows and retention before use. Local model dependencies may also download models. Use synthetic data for issues, tests and demos.

Job records, artifact records and local audit events are eligible for deletion 24 hours after creation; the running API cleans them up at startup and approximately every minute. Cleanup does not delete blobs, custom caches, logs, backups or provider data, and does not run while the API is stopped. The deletion endpoint has the same limitations and does not cancel in-flight processing; export omits raw CV/JD content. Verify retention and deletion end-to-end for each deployment; these endpoints alone do not establish GDPR compliance.

The default taxonomy uses an [ESCO v1.2.1 English skills snapshot](backend/src/ats_checker/taxonomy/ESCO_PROVENANCE.md) and [ONS SOC 2020](backend/src/ats_checker/taxonomy/SOC_2020_PROVENANCE.md). ESCO's coverage and labels differ from the former sample data; fuzzy matches can be wrong and should be reviewed.

The UK SOC–ESCO crosswalk is **experimental**, not an official mapping. Its legacy skill identifiers do not resolve against the bundled official ESCO records, so the bundled mappings currently add no skills. Its SOC codes have not been reconciled and can describe the wrong occupation; for example, code `2136` is an IT testing role in SOC 2020, not a software developer. Setting `TAXONOMY_DATA_DIR` loads caller-provided CSVs, including a crosswalk when present. If a custom ESCO index resolves its identifiers, generated or pending mappings can add preferred skills not explicitly present in the JD. Review results and do not treat crosswalk labels or confidence as validation.

## Quick start

### Backend

Requires Python 3.13 or newer and [uv](https://docs.astral.sh/uv/). Some dependencies are large and document/model processing may need additional system resources.

```bash
cd backend
uv sync --dev
uv run uvicorn ats_checker.api.app:app --reload
# API documentation: http://localhost:8000/docs
```

Without a configured SQL server the API uses an in-memory job manager; jobs do not survive restart or coordinate across processes. If SQL connection fails, it falls back to memory. SQL deployments must apply `uv run alembic upgrade head` before starting this version. Existing jobs created before per-job tokens cannot be accessed through the API and will expire under the retention policy. CV validation runs in the API request; the Service Bus worker currently does not execute the validation pipeline.

### Frontend

With the backend running locally:

```bash
cd frontend
npm ci
npm run dev
# http://localhost:3000
```

The server-side proxy uses `API_URL` (default `http://localhost:8000`), not `NEXT_PUBLIC_API_URL`. For a separate backend, set `API_URL` in `frontend/.env.local`; the URL must be reachable **from the Next.js server**. The proxy has a 30-second timeout.

For local development with Docker Compose:

```bash
docker compose -f docker-compose.dev.yml up --build
```

The local configuration uses in-memory job storage; jobs do not survive an API restart. The Compose smoke test and SQL Server/Azure SQL migrations have not been validated for this release; verify them before relying on those deployment paths.

### CLI

```bash
cd backend
uv run ats-checker validate path/to/cv.pdf --jd path/to/jd.txt --format table
uv run ats-checker list-profiles
uv run ats-checker list-ats
```

## Development

```bash
cd backend && uv run pytest tests/unit/ -q && uv run ruff check src/ && uv run mypy src/
cd ../frontend && npm test && npm run typecheck
```

See [backend](backend/README.md) and [frontend](frontend/README.md) for configuration and commands, [contributing](CONTRIBUTING.md) for contribution guidance, and [security](SECURITY.md) for reporting guidance.

## Repository and design

The [documentation site](https://azebro.github.io/ats-checker/) includes setup,
API usage, deployment, design research and historical plans. To build it locally:

```bash
python -m pip install -r docs-requirements.txt
python scripts/prepare_docs.py
mkdocs serve
```

- `backend/`: Python/FastAPI API, pipeline, CLI and worker.
- `frontend/`: Next.js interface and API proxy.
- `infra/`: Azure infrastructure and deployment scripts; see [infra README](infra/README.md).
- `docs/`: [architecture](docs/architecture.md), [scoring design](docs/ats_process.md), [UK/EU research](docs/uk-eu-research.md), and [deployment guide](docs/deployment-guide.md).
- `plans/`: historical plans and [progress tracker](plans/progress.md); plans describe intent and may differ from implementation.

Scoring combines parseability, section completeness, JD alignment when provided, consistency and penalties. Parsing, matching, market rules and simulations are imperfect; inspect recommendations rather than relying solely on a score.

## Licence

Project code is licensed under [AGPL-3.0-only](LICENSE). Third-party code, models and data may have different terms; see [third-party notices](THIRD_PARTY_NOTICES.md). Their provenance and redistribution review is not yet complete.
