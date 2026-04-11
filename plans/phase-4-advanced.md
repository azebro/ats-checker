# Phase 4: Advanced Features (8–12 weeks)

[← Phase 3: EU Expansion](phase-3-eu-expansion.md) | [Testing Strategy](testing-strategy.md)

---

## Sprint 4.1 — ATS Profile Simulation (3–4 weeks)

**Components:** C18 (complete)

**Deliverables:**
- ATS vendor profiles: Workday, Taleo, Greenhouse, Lever, iCIMS, SuccessFactors, Bullhorn, Trac (NHS), Oleeo
- European ATS profiles: Personio (DACH), Teamtailor (Nordics), SmartRecruiters, Tribepad
- Per-vendor scoring heuristics (referencing ATS Screener patterns)
- Multi-ATS comparison report: "How your CV scores on each major ATS"
- Profile-specific fix recommendations

**Testing:**
- Unit tests for each ATS profile's scoring heuristics
- Comparative tests: same CV produces differentiated scores across profiles
- Regression tests: profile changes don't break base scoring
- Documentation tests: verify each profile's heuristic sources are referenced

---

## Sprint 4.2 — Cover Letter + Deep Semantic + CLI (3–4 weeks)

**Components:** C16 (extended), C19, C21 (CLI)

**Deliverables:**
- Cover letter validation module: parseability (0–10), content relevance (0–10), structure (0–5), consistency (0–5)
- Cover letter binary checks: text extractable, name present, no hidden text, keyword overlap with JD
- Deep semantic matching: section-level SBERT similarity (experience section vs JD responsibilities, skills section vs JD requirements)
- Click CLI wrapping FastAPI client: `ats-checker validate cv.pdf --jd jd.txt --profile uk --format json`
- CLI output formats: JSON, human-readable table, markdown

**Testing:**
- Unit tests for cover letter scoring dimensions
- Unit tests for cover letter binary checks
- Unit tests for section-level semantic matching
- CLI integration tests: all commands and flags
- CLI output format tests: JSON schema validation, table formatting

---

## Sprint 4.3 — Performance, Polish, Production Hardening (2–3 weeks)

**Deliverables:**
- Caching layer: LLM response caching for identical inputs (Redis or in-memory)
- Rate limiting: API rate limits per client
- Performance optimization: profiling and bottleneck resolution
- API versioning strategy
- Production monitoring dashboards (Application Insights)
- Alerting rules (error rate, latency P95, LLM cost)
- Documentation: API reference, deployment guide, runbook

**Testing:**
- Performance benchmarks: response time targets (P50 < 5s, P95 < 15s for full pipeline)
- Load tests: concurrent request handling
- Cache effectiveness tests: verify cache hits reduce LLM calls
- Monitoring tests: verify metrics appear in Application Insights

---

## Phase 4 Exit Criteria

- ✅ ATS profile simulation for 13 vendor profiles (9 UK/global + 4 EU)
- ✅ Cover letter validation operational
- ✅ CLI tool functional with all features
- ✅ Response time P95 < 15s
- ✅ Production monitoring and alerting configured
- ✅ Full API documentation published
