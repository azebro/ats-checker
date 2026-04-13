# Phase 6: Hardening + Scale

[← Phase 5: Production Readiness](phase-5-production-readiness.md) | [Overview](00-overview.md) | [Phase 7: Deployment Streamlining →](phase-7-deployment-streamlining.md)

---

> **Scope:** Security hardening, full async pipeline, E2E testing, performance, and operational maturity. These items are deferred from Phase 5 because they require Phase 5 deliverables or involve significant design/cost decisions.

---

## Sprint 6.1 — Authentication + Authorization

**Goal:** Secure GDPR data endpoints and establish auth baseline for production exposure.

**Deliverables:**
- Auth layer for GDPR endpoints (`/api/v1/user/data/{job_id}`) — anonymous `job_id` as sole authorization is insufficient (deferred #4)
- Token-based access: job creator receives a signed token at creation; token required for export/delete
- Rate limiting per-token to prevent enumeration
- Threat model documenting attack surface and mitigations
- Security tests: unauthorized access blocked, token expiry, replay protection

**Dependencies:** None — can start independently

---

## Sprint 6.2 — Full Async Queue Processing

**Goal:** Complete the API → Blob → Service Bus → Worker → SQL pipeline so CV processing is truly asynchronous.

**Deliverables:**
- API endpoint changes: `POST /api/v1/cv/validate` uploads to Azure Blob Storage, creates job in SQL, enqueues Service Bus message, returns job ID immediately
- Worker processes queue messages: downloads from Blob, runs pipeline, writes results to SQL
- Job status polling works across API and Worker (shared SQL state from Phase 5 Sprint 5.4)
- Retry logic with exponential backoff (3 attempts)
- Dead-letter queue handling for permanently failed jobs
- Idempotency keys prevent duplicate processing

**Dependencies:** Phase 5 Sprint 5.2 (Worker skeleton), Sprint 5.4 (SQL persistence)

---

## Sprint 6.3 — Infrastructure Security Hardening

**Goal:** Harden Azure infrastructure for production security posture.

**Deliverables:**
- Service Bus upgrade to Premium tier for private endpoint support (deferred #14)
- AI Search `disableLocalAuth: true` once RBAC verified end-to-end (deferred #15)
- GPU module: implement NC-series VM or AKS GPU node pool for production OCR (deferred #16)
- Storage lifecycle policy enforcement: verify 24h deletion guarantee (deferred #24)
- Deploy script: validate ACR tag existence before deploy (deferred #9)
- Network security review: verify all data-plane traffic uses private endpoints in prod

**Dependencies:** None — infrastructure changes independent of code

---

## Sprint 6.4 — E2E + Performance Testing

**Goal:** Browser-based end-to-end tests and load testing benchmarks.

**Deliverables:**
- Playwright E2E test suite (~20 tests per testing strategy):
  - Upload flow (PDF + DOCX)
  - Results display (all score dimensions)
  - Profile selection
  - Error handling
  - Data export + deletion
  - Responsive design checks
- Performance benchmarks:
  - Single document P95 latency < 30s (cloud LLM path)
  - Throughput: ≥10 concurrent validations
  - Worker queue drain rate
  - Memory/CPU profiling under load
- Load testing framework (k6 or Locust)
- Performance regression tests in CI (optional gate)

**Dependencies:** Phase 5 Sprint 5.3 (Frontend test infra), Sprint 6.2 (Async pipeline)

---

## Sprint 6.5 — Multilingual + Distributed Cache

**Goal:** Expand beyond English-only processing and prepare for multi-instance scaling.

**Deliverables:**
- Multilingual LLM prompts for entity extraction (German, French, Dutch, Spanish, Italian as priority)
- CEFR language level extraction from non-English CVs
- Europass multilingual section heading recognition
- Redis LLM response cache (replace in-memory for multi-instance deployments)
- Azure AI Search integration for taxonomy (replace in-memory index for production scale)
- Cache invalidation strategy for taxonomy updates

**Dependencies:** Phase 5 Sprint 5.5 (Taxonomy), Sprint 6.2 (Multi-instance readiness)

---

## Phase 6 Exit Criteria

- [ ] GDPR endpoints require authentication token
- [ ] CV processing runs asynchronously via Service Bus queue
- [ ] All Azure services use private endpoints in production
- [ ] GPU compute available for OCR workloads
- [ ] ≥20 Playwright E2E tests passing
- [ ] P95 latency < 30s for single document validation
- [ ] Load test demonstrates ≥10 concurrent validations
- [ ] At least 3 non-English languages supported for extraction
- [ ] Redis cache operational for multi-instance deployments
