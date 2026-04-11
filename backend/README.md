# ATS Checker Backend

Phase 0 backend scaffold for the ATS CV Validator.

## Quick start

```bash
uv sync --dev
uv run uvicorn ats_checker.api.app:app --reload
```

## Useful commands

- `make setup` — install dependencies
- `make dev` — run the FastAPI app locally
- `make test` — execute the test suite
- `make lint` — run Ruff checks
- `make typecheck` — run mypy in strict mode
