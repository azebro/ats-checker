# Testing Strategy

[← Phase 4: Advanced Features](phase-4-advanced.md) | [Overview](00-overview.md)

---

## Test Pyramid

```
                    ╱╲
                   ╱  ╲           E2E (Playwright)
                  ╱    ╲          ~20 tests
                 ╱──────╲
                ╱        ╲        Integration
               ╱          ╲       ~80 tests
              ╱────────────╲
             ╱              ╲     Unit
            ╱                ╲    ~400+ tests
           ╱──────────────────╲
```

---

## Coverage Targets by Module

| Module | Target | Rationale |
|--------|--------|-----------|
| `scoring/` | 95% | Critical business logic — determines user-facing scores |
| `pipeline/` | 90% | Core processing flow — bugs here affect everything |
| `extractors/` | 85% | Complex regex/NLP logic — high bug surface area |
| `matchers/` | 85% | Matching accuracy is a key differentiator |
| `taxonomy/` | 85% | Data integrity is critical |
| `parsers/` | 80% | Adapter code — integration tests more valuable |
| `api/` | 80% | Request/response handling |
| `llm/` | 80% | Provider abstraction — mock-heavy |
| **Overall** | **≥85%** | Enforced in CI |

---

## Specialized Test Types

| Type | Purpose | When |
|------|---------|------|
| **Bake-off** | Validate tool stack against acceptance criteria | Phase 1 Sprint 0 |
| **Accuracy** | Measure precision/recall on labeled datasets | Phase 2+ |
| **Regression** | Known-failure CVs that must keep passing | Every CI run |
| **Compatibility** | Test against actual ATS outputs | Phase 4 |
| **Performance** | Response time and throughput benchmarks | Phase 4 |
| **Security** | Upload validation, MIME sniffing, file-bomb rejection | Every CI run |
| **Privacy** | Redaction correctness, deletion propagation | Every CI run |
| **GDPR compliance** | Data deletion, export, redaction verification | Phase 3+ |
| **Accessibility** | WCAG 2.1 AA compliance for frontend | Phase 3+ |

---

## Evaluation Quality Gates

Beyond code coverage, these quality gates ensure the product works correctly:

### Extraction Quality (Phase 1+)
- **Golden outputs:** hand-verified CandidateRecord JSON for every test CV — assertions compare extracted vs expected
- **Per-stage metrics:** section detection accuracy, contact extraction recall, date parsing accuracy — tracked per corpus segment
- **Provider regression:** when LLM model/prompt changes, re-run full eval suite and diff results

### Matching Quality (Phase 2+)
- **Labeled CV+JD pairs:** 20 hand-labeled pairs with expected match results (matched, partial, missing per skill)
- **Precision/recall tracking:** per match type (exact, fuzzy, semantic)
- **Calibration vs human judgment:** 10 CV+JD pairs scored by 3 humans, compare to system score

### Corpus Versioning
- Evaluation corpus stored in `backend/tests/fixtures/` with version tags
- New corpus versions trigger full regression comparison
- Metrics tracked over time: accuracy trend, failure rate by format, cost per document

### Cost & Latency Tracking
- Per-document LLM cost tracked in Application Insights custom metrics
- P50/P95 latency per pipeline stage
- Budget alerts if cost/doc exceeds $0.10 threshold

---

## Commands Reference

```bash
# Development
make setup              # Create venv, install deps with uv
make dev                # Start local dev server (docker-compose up)
make dev-gpu            # Start with GPU support (docker-compose -f docker-compose.gpu.yml up)

# Testing
make test               # Run unit tests
make test-unit          # Run unit tests only
make test-integration   # Run integration tests
make test-bakeoff       # Run bake-off validation tests
make test-all           # Run all tests
make coverage           # Run tests with coverage report
pytest tests/unit/test_scoring_engine.py          # Single test file
pytest tests/unit/test_scoring_engine.py::test_parseability_dimension  # Single test

# Code Quality
make lint               # ruff check + ruff format --check
make format             # ruff format (auto-fix)
make typecheck          # mypy --strict

# Infrastructure
make infra-dev          # Deploy dev infrastructure (az deployment)
make infra-test         # Deploy test infrastructure
make infra-prod         # Deploy prod infrastructure (requires approval)

# Docker
make build              # Build backend Docker image
make push               # Push to ACR
```
