UV ?= uv

.PHONY: setup dev test test-unit test-integration lint format typecheck build coverage

setup:
	$(UV) sync --dev

dev:
	$(UV) run uvicorn ats_checker.api.app:app --reload --host 0.0.0.0 --port 8000

test: test-unit

test-unit:
	$(UV) run pytest -m "not integration"

test-integration:
	$(UV) run pytest -m integration

lint:
	$(UV) run ruff check .
	$(UV) run ruff format --check .

format:
	$(UV) run ruff check --fix .
	$(UV) run ruff format .

typecheck:
	$(UV) run mypy src

build:
	docker build -t ats-checker-backend .

coverage:
	$(UV) run pytest --cov=ats_checker --cov-report=term-missing
