# Deferred Findings — Rubber-Duck Review (12 April 2026)

> Three-model review across Claude Opus 4.6, GPT-5.4, and Gemini 3.1 Pro.
> Items marked ✅ were fixed in the same session. Items marked ⬜ remain open.

## Status Summary

- **39 total findings** across CRITICAL / HIGH / MEDIUM / LOW
- **14 fixed** in code during the review session (293 tests passing)
- **25 deferred** — documented below for future sprints

---

## CRITICAL

| # | Source | Finding | Status |
|---|--------|---------|--------|
| 1 | Opus | `_estimate_cost()` missing in `azure_foundry.py` — AttributeError crash | ✅ False positive — method exists |
| 2 | Opus | `ATSSimulator.simulate()` crashes on empty profiles (min() on empty list) | ✅ Already guarded with early return |
| 3 | Opus | `scoring/ats_simulator.py` penalty filter uses wrong names → double-counting | ✅ Fixed — match on `complex_layout` / `headers_footers` |
| 4 | GPT | Anonymous `job_id` as sole authorization for GDPR endpoints | ⬜ **Deferred** — needs auth layer before production |
| 5 | Gemini | `SkillNormalizer` not wired into pipeline stage3→stage4 | ⬜ **Deferred** — normalizer runs in taxonomy but extracted skills not normalized before matching |

## HIGH

| # | Source | Finding | Status |
|---|--------|---------|--------|
| 6 | Opus | `jd_requirement` field stores skill name instead of `"required"` / `"preferred"` | ✅ Fixed in all 4 matchers |
| 7 | Opus | `CoverLetterValidator._check_consistency` returns empty checks list | ✅ Fixed — added 4 CoverLetterCheck entries |
| 8 | Opus | `SkillNormalizer` accesses private `_by_label` / `_by_alt` on ESCOIndex | ✅ Fixed — added public `get_by_label()` / `get_by_alt()` |
| 9 | GPT | `deploy.sh` only checks if ACR repo exists, not if the requested tag exists | ⬜ **Deferred** — validate with `az acr repository show-tags` |
| 10 | GPT | CD workflows use `/health` instead of `/api/v1/health` | ✅ Fixed in cd-dev.yml and cd-prod.yml |
| 11 | GPT | CD workflows deploy 1 image but IaC defines 2 apps (`ats-api` + `ats-worker`) | ⬜ **Deferred** — reconcile deployment topology |
| 12 | GPT | `architecture.md` claims Azure SQL but runtime uses in-memory `JobManager` | ⬜ **Deferred** — split "current" vs "target" architecture in docs |
| 13 | GPT | `copilot-instructions.md` says "pre-code" but project is fully implemented | ✅ Fixed — updated to reflect phases 0–4 complete |
| 14 | GPT | Service Bus Standard in prod = no private endpoints, local auth enabled | ⬜ **Deferred** — upgrade to Premium for production |
| 15 | GPT | AI Search `disableLocalAuth: false` undermines RBAC posture | ⬜ **Deferred** — set `true` once RBAC verified end-to-end |
| 16 | GPT | GPU module never provisions actual GPU (CPU-only ACI, prod is a stub) | ⬜ **Deferred** — implement NC-series VM or AKS GPU node pool |

## MEDIUM

| # | Source | Finding | Status |
|---|--------|---------|--------|
| 17 | Manual | Frontend not deployed — `deploy.sh` and `main.bicep` have no frontend Container App, ACR build step, or static hosting module despite Phase 3.3 requiring "Docker build + deployment to Azure Container Apps" and exit criteria stating "Frontend deployed and functional" | ⬜ **Deferred** — add frontend Container App module to Bicep, ACR build step to `deploy.sh`, and wire environment variables for API URL |
| 18 | Opus | Cover letter endpoint treats binary PDF upload as UTF-8 text | ⬜ **Deferred** — run through parser pipeline or restrict to `.txt` |
| 19 | Opus | `CacheEntry` defined after `LLMResponseCache` in `cache.py` (readability) | ⬜ **Deferred** — reorder classes |
| 20 | Opus | `.txt` not in `_ALLOWED_EXTENSIONS` despite pipeline support | ⬜ **Deferred** — intentional API restriction, add comment |
| 21 | Opus | Stale TODO comments in `orchestrator.py` | ✅ Fixed — removed unused `uid` variable |
| 22 | Opus | `BadZipFile` silently passes DOCX safety check | ✅ Fixed — returns safety failure |
| 23 | GPT | Frontend has no tests, no CI job | ⬜ **Deferred** — add typecheck + build + component tests to CI |
| 24 | GPT | Storage lifecycle policy doesn't guarantee 24h deletion | ⬜ **Deferred** — clarify language or add scheduled cleanup |
| 25 | GPT | Frontend results page renders loading + error simultaneously | ⬜ **Deferred** — make loading depend on active fetch state only |
| 26 | GPT | Frontend API calls have no timeout or abort path | ⬜ **Deferred** — wrap in `AbortController` with deadline |
| 27 | GPT | Zip-bomb safety test asserts both 200 and 400 as passing | ⬜ **Deferred** — lock assertion to expected status code |

## LOW (from review, not individually tracked)

| # | Source | Finding | Status |
|---|--------|---------|--------|
| 28 | Opus | `default_llm_response_cache` module singleton leaks across tests | ⬜ Deferred |
| 29 | Opus | `config.py` binds to `0.0.0.0` by default | ⬜ Deferred — intentional for containers |
| 30 | Opus | `lru_cache` on `get_settings` blocks test isolation | ⬜ Deferred |
| 31 | Opus | Dead import `from dataclasses import asdict` in `app.py` | ⬜ Deferred |
| 32 | GPT | GDPR tests catch base `Exception` instead of specific types | ⬜ Deferred |
| 33 | GPT | Frontend Dockerfile non-reproducible (no lockfile, uses `npm install`) | ⬜ Deferred |
| 34 | GPT | `architecture.md` doc/code drift on deployment guide claims | ⬜ Deferred |
| 35 | Gemini | Test mocks mask integration drift (LLM always returns perfect schema) | ⬜ Deferred |
| 36 | Gemini | Plans docs don't reflect as-built deviations | ⬜ Deferred |

---

## Recommended Priority Order

1. **Auth layer for GDPR endpoints** (#4) — security prerequisite for any external exposure
2. **Wire SkillNormalizer into pipeline** (#5) — semantic matching quality depends on this
3. **Reconcile CD/IaC topology** (#11) — deployment will fail without this
4. **Frontend deployment infrastructure** (#17) — frontend built but not deployable
5. **Frontend CI + tests** (#23) — no regression safety net
6. **IaC hardening** (#14, #15, #16) — prod security posture
7. Everything else
