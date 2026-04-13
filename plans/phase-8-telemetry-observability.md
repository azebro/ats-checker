# Phase 8: Telemetry & Observability

[← Phase 7: Deployment Streamlining](phase-7-deployment-streamlining.md) | [Overview](00-overview.md)

---

> **Scope:** Implement end-to-end observability across the full stack using OpenTelemetry (OTel) with Azure Monitor / Application Insights as the exporter. Covers structured logging, distributed tracing, custom business metrics, frontend instrumentation, alerting, and dashboards.

---

## Problem Statement

The application has **basic** Application Insights wiring (infrastructure deployed, connection string passed to containers, a single `configure_azure_monitor()` call) but lacks the instrumentation depth needed to operate, debug, and optimise in production:

| Area | Current State | Impact |
|------|---------------|--------|
| **Structured logging** | ❌ Plain text `logging.basicConfig()` | Logs are hard to query, filter, and correlate in Log Analytics |
| **Distributed tracing** | ❌ No trace/span propagation | Cannot follow a request across API → Worker → LLM → SQL |
| **Custom metrics** | ❌ None exported | No visibility into validation throughput, score distribution, LLM costs |
| **Frontend telemetry** | ❌ None | Client-side errors, page performance, and user interactions are invisible |
| **Worker / Queue observability** | ❌ None | Async job processing — the primary user-facing path — is a black box |
| **Alerts & dashboards** | ❌ None configured | No proactive detection of errors, latency spikes, or cost anomalies |
| **Audit log persistence** | ⚠️ In-memory only | GDPR audit events are lost on restart |
| **Health checks** | ⚠️ Basic `/health` | No dependency health (SQL, Service Bus, LLM endpoint) |

### Guiding Principles

1. **OTel-native, vendor-portable** — use OpenTelemetry APIs/SDKs for instrumentation; Azure Monitor is the exporter, not the API surface
2. **Privacy-first** — define PII redaction rules and sampling policy _before_ any instrumentation goes live; CV text, JD text, LLM prompts/responses, emails, phone numbers, and filenames must never leak into telemetry
3. **Ops telemetry ≠ audit store** — Application Insights is for operational observability; GDPR audit records are persisted durably in SQL with sanitised copies sent to App Insights
4. **Low overhead** — instrumentation must not measurably degrade request latency or throughput; sampling protects cost and performance under load

---

## Sprint 8.1 — Telemetry Contract & Backend OTel Foundation

**Goal:** Establish the telemetry contract (naming, privacy, sampling) and upgrade the backend from basic App Insights init to full OTel-instrumented structured logging and tracing.

### 8.1.1 — Telemetry Contract (must be first)

Define and document the project-wide telemetry standards:

- **Cloud role names:** `ats-api`, `ats-worker`, `ats-frontend-server`, `ats-frontend-browser`
- **Standard attributes / custom dimensions:**
  - `job_id` — ⚠️ allowed only as low-cardinality correlation, never combined with PII
  - `validation_mode` — `standalone` | `full`
  - `pipeline_stage` — `triage` | `layout` | `extraction` | `matching` | `scoring`
  - `environment` — `dev` | `test` | `prod`
- **PII redaction rules (blocklist):**
  - Never capture: request/response bodies, CV text, JD text, LLM prompts/responses, email addresses, phone numbers, filenames, auth headers, cookies
  - Allowlist headers: `traceparent`, `tracestate`, `x-request-id`, `x-process-time`, `content-type`, `user-agent`
- **Sampling policy:**
  - Dev/test: 100% (no sampling) for easy debugging
  - Prod: adaptive sampling — baseline 25%, errors/exceptions always 100%, audit events always 100%
  - Daily ingestion cap configured per environment to control cost
- **Metric naming convention:** `ats.<domain>.<metric>` (e.g., `ats.validation.count`)

### 8.1.2 — Structured Logging

- Replace `logging.basicConfig(format=...)` with structured JSON logging
- Use `python-json-logger` (or `structlog`) to emit JSON log records
- Log records automatically include: `timestamp`, `level`, `logger`, `message`, `trace_id`, `span_id`, `request_id`
- Configure `opentelemetry-instrumentation-logging` to inject OTel context into log records
- All existing `logger.info/warning/error` calls continue to work unchanged

### 8.1.3 — FastAPI Auto-Instrumentation

- Add `opentelemetry-instrumentation-fastapi` for automatic span creation per request
- Verify route-template grouping (e.g., `/api/v1/jobs/{job_id}` not `/api/v1/jobs/abc-123`) to avoid cardinality explosion
- Enhance `configure_azure_monitor()` call with:
  - `cloud_role_name="ats-api"`
  - `resource` attributes (service name, version, environment)
  - `enable_live_metrics=True`
  - Sampling configuration per telemetry contract

### 8.1.4 — Request Correlation

- Add middleware to generate `X-Request-ID` if not present in incoming request
- Propagate W3C Trace Context (`traceparent` / `tracestate`) headers on all outbound HTTP calls
- Include `request_id` in structured log records and response headers

### 8.1.5 — Pipeline Stage Spans

- Wrap each pipeline stage (triage → layout → extraction → matching → scoring) in a custom OTel span
- Record span attributes: `pipeline_stage`, `validation_mode`, `document_format`
- Record span events for key transitions (e.g., "fallback to PyMuPDF", "LLM extraction started")

### 8.1.6 — Health Check Enhancement

- **Liveness probe** (`/healthz`): process is alive (fast, no dependencies)
- **Readiness probe** (`/readyz`): SQL connection alive, Service Bus reachable (cheap checks only)
- **Deep diagnostics** (`/api/v1/health/detailed`): optional richer dependency test (SQL, Service Bus, Blob Storage, LLM endpoint) — do NOT call LLM on every probe to avoid cost/latency
- Configure Container Apps liveness + readiness probes in Bicep

### Deliverables

- `src/ats_checker/core/telemetry.py` — centralised OTel configuration module
- `src/ats_checker/core/telemetry_contract.py` — constants for role names, metric names, attribute keys, PII blocklist
- Updated `src/ats_checker/api/app.py` — uses new telemetry module
- Updated `src/ats_checker/api/middleware.py` — request ID + correlation
- Updated `src/ats_checker/pipeline/orchestrator.py` — pipeline stage spans
- `docs/observability.md` — telemetry contract documentation
- Updated health endpoints with dependency checks

### Acceptance Criteria

- All API requests produce structured JSON logs with trace context
- Application Map in App Insights shows `ats-api` as a cloud role
- Each pipeline stage appears as a child span under the request span
- Health probes return dependency status; Container Apps probes configured
- No PII present in any trace, log, or metric dimension (verified by manual inspection + test)

### New Dependencies

```
opentelemetry-instrumentation-fastapi
opentelemetry-instrumentation-logging
python-json-logger
```

---

## Sprint 8.2 — Backend Deep Instrumentation & Business Metrics

**Goal:** Instrument all external dependencies, define custom business metrics, and add worker/queue observability.

### 8.2.1 — Dependency Auto-Instrumentation

Add OTel instrumentors for all external calls:

| Dependency | Instrumentor Package | What it Traces |
|------------|---------------------|----------------|
| SQLAlchemy / DB | `opentelemetry-instrumentation-sqlalchemy` | SQL queries, connection pool, latency |
| HTTP clients (httpx) | `opentelemetry-instrumentation-httpx` | LLM API calls, external services |
| Azure SDK | `opentelemetry-instrumentation-azure-sdk` | Blob Storage, Key Vault, AI Foundry |
| Service Bus | Azure Monitor distro (built-in) | Message send/receive, queue operations |

Verify that the Azure Monitor distro doesn't duplicate spans when combined with explicit instrumentors. Pin OTel contrib versions carefully — validate Python 3.13 compatibility in CI.

### 8.2.2 — Worker / Queue Observability

The worker is the primary processing path for async validations — it must be fully instrumented:

- **Worker lifecycle telemetry:** startup, shutdown, graceful drain
- **Message processing spans:**
  - Dequeue span with `traceparent` from message metadata (correlates back to API enqueue span)
  - Process span wrapping pipeline execution
  - Complete/abandon/dead-letter outcome recorded as span status
- **Queue metrics:**
  - `ats.queue.wait_duration_ms` (histogram) — time from enqueue to dequeue
  - `ats.queue.dead_letter.count` (counter) — dead-lettered messages by reason
  - `ats.queue.active_messages` (gauge) — current queue depth (polled)
  - `ats.worker.processing_duration_ms` (histogram) — worker-side processing time
- **Trace context propagation:** `traceparent` written into Service Bus message application properties on enqueue, read on dequeue
- Separate `cloud_role_name="ats-worker"` for Application Map differentiation

### 8.2.3 — Custom Business Metrics

Define and emit OTel metrics via the Metrics API:

| Metric Name | Type | Tags | Description |
|-------------|------|------|-------------|
| `ats.validation.count` | Counter | `mode`, `status` | Total validations (standalone/full, success/failure) |
| `ats.validation.duration_ms` | Histogram | `mode` | End-to-end processing time |
| `ats.validation.score` | Histogram | `mode` | Score distribution (bucketed, never linked to user identity) |
| `ats.pipeline.stage_duration_ms` | Histogram | `stage` | Per-stage processing time |
| `ats.llm.cost_usd` | Counter | `provider`, `model` | LLM cost per request |
| `ats.llm.latency_ms` | Histogram | `provider`, `model` | LLM API call latency |
| `ats.llm.token_count` | Counter | `provider`, `model`, `direction` | Token usage (input/output) |
| `ats.upload.size_bytes` | Histogram | `format` | Uploaded file sizes |
| `ats.upload.rejected.count` | Counter | `reason` | Rejections (too large, invalid format, unsafe content) |
| `ats.error.count` | Counter | `error_type` | Error breakdown by type |
| `ats.extraction.fallback.count` | Counter | `from`, `to` | Parser/extractor fallback events |
| `ats.cache.operation` | Counter | `operation`, `result` | Cache hit/miss tracking |
| `ats.job.stuck.count` | Gauge | — | Jobs exceeding expected processing time |

**Cardinality guardrails:** Never use `job_id`, filename, email, raw error message, or full URL path as a metric tag. Only low-cardinality enum values.

### 8.2.4 — Audit Logger Integration

- Persist GDPR audit events (`data_access`, `data_deletion`, `data_export`, `processing`, `redaction`) **durably in SQL** as the canonical audit store
- Send sanitised operational copies to Application Insights as custom events (`ats.audit.*`) for cross-correlation with request traces
- Add timestamp and correlation ID to `AuditEvent` model
- Audit events are **never sampled** — always exported at 100%

### 8.2.5 — Exception Tracking

- Add ASGI exception-handling middleware that captures unhandled exceptions as Application Insights exception telemetry
- Record exception type, message (sanitised — no PII), and stack trace
- Correlate with request span and structured log entry

### Acceptance Criteria

- Application Map shows: `ats-api` → SQL, Service Bus, LLM, Blob Storage, `ats-worker`
- End-to-end distributed trace visible from API request → queue → worker → pipeline stages → LLM call → SQL write
- Custom metrics visible in Metrics Explorer with correct tags
- Queue dead-letters and stuck jobs appear in telemetry
- Audit events persisted in SQL AND visible in App Insights custom events
- No PII in any telemetry (verified by inspection)

### New Dependencies

```
opentelemetry-instrumentation-sqlalchemy
opentelemetry-instrumentation-httpx
```

---

## Sprint 8.3 — Frontend Instrumentation

**Goal:** Add observability to both the Next.js server runtime and the browser client, with distributed trace correlation to the backend.

### 8.3.1 — Next.js Server-Side Instrumentation

Next.js App Router executes Server Components, Route Handlers, and Middleware on the Node.js server:

- Install `@azure/monitor-opentelemetry` for the Node.js server runtime
- Configure in `instrumentation.ts` (Next.js instrumentation hook) — must be called before any other imports
- Set `cloud_role_name="ats-frontend-server"`
- Auto-instruments: incoming HTTP requests, outgoing fetch calls to backend API
- Propagates `traceparent` header on all API calls to backend

### 8.3.2 — Browser Client Instrumentation

Server Components don't run in the browser — client-side telemetry requires a separate SDK:

- Install `@microsoft/applicationinsights-web` for browser telemetry
- Initialise in a client-side provider component (`TelemetryProvider`) wrapping the app layout
- Set `cloud_role_name="ats-frontend-browser"`
- Connection string injected via `NEXT_PUBLIC_APPLICATIONINSIGHTS_CONNECTION_STRING` environment variable
- **Note:** browser connection string is effectively public; control abuse via daily cap + sampling

Track:

- **Page views** and route changes (App Router navigation is client-side after initial load)
- **Client-side errors** via React error boundaries → `trackException()`
- **Web Vitals** (LCP, FID/INP, CLS, TTFB) as custom metrics via `web-vitals` library → `trackMetric()`
- **Custom events:**
  - `upload_started` — user initiates CV upload
  - `upload_completed` — upload succeeds (with duration, file size)
  - `upload_failed` — upload fails (with error type, no filename)
  - `report_viewed` — user views validation report
  - `report_downloaded` — user downloads report

### 8.3.3 — End-to-End Trace Correlation

- Server-side `fetch()` calls include `traceparent` header → backend picks up trace context
- Browser SDK correlation: API calls made from the browser include `Request-Id` / `traceparent` headers → backend returns `Request-Context` header for client-side correlation
- Application Map should show: `ats-frontend-browser` → `ats-frontend-server` → `ats-api`

### 8.3.4 — Frontend Health & Error Handling

- Add Next.js `error.tsx` boundaries that report to Application Insights
- `not-found.tsx` pages tracked as page views (not errors)
- Global unhandled rejection / error handlers in client provider

### Deliverables

- `frontend/src/lib/telemetry.ts` — server-side OTel configuration
- `frontend/src/instrumentation.ts` — Next.js instrumentation hook
- `frontend/src/components/providers/TelemetryProvider.tsx` — browser-side App Insights provider
- Updated `frontend/next.config.mjs` — environment variable passthrough
- Updated error boundaries with telemetry integration

### Acceptance Criteria

- Application Map shows 4 roles: `ats-frontend-browser`, `ats-frontend-server`, `ats-api`, `ats-worker`
- End-to-end trace from browser click → server component → API → worker visible in Transaction Search
- Web Vitals (LCP, INP, CLS) visible in Metrics Explorer
- Client-side JavaScript errors captured with stack traces
- Custom events (upload, report viewed) visible in App Insights Events
- No PII in browser telemetry (no filenames, no CV content)

### New Dependencies

```
# frontend/package.json
@azure/monitor-opentelemetry
@microsoft/applicationinsights-web
web-vitals
```

---

## Sprint 8.4 — Infrastructure: Alerts, Dashboards & Workbooks

**Goal:** Deploy alert rules, dashboards, and operational tooling via Bicep so they are reproducible and version-controlled.

### 8.4.1 — Alert Rules (Bicep)

Create `infra/modules/monitoring-alerts.bicep`:

| Alert | Condition | Severity | Notes |
|-------|-----------|----------|-------|
| **High error rate** | Exceptions > 5% of requests in 5-min window | Sev 2 | Minimum 20 requests volume guard |
| **Slow API responses** | P95 request duration > 10s in 5-min window | Sev 3 | Excludes health probes |
| **Worker processing slow** | P95 `ats.worker.processing_duration_ms` > 60s | Sev 2 | Catches stuck jobs |
| **Queue depth growing** | `ats.queue.active_messages` > 100 sustained 15 min | Sev 3 | Indicates worker can't keep up |
| **Dead letters** | `ats.queue.dead_letter.count` > 0 in 15-min window | Sev 2 | Any dead letter is actionable |
| **Container restarts** | Replica restart count > 3 in 15-min window | Sev 2 | Crash loop detection |
| **LLM cost spike** | `ats.llm.cost_usd` > daily threshold | Sev 3 | Per-environment thresholds |
| **Telemetry silence** | No telemetry from `ats-api` for 10 min | Sev 1 | Service may be down |
| **Availability (synthetic)** | Synthetic URL ping < 99% in 15 min | Sev 2 | Replaces noisy low-traffic % alerts |

All alerts route to an Action Group (email initially; Slack/Teams webhook added later).

### 8.4.2 — Azure Monitor Workbook (Bicep)

Create `infra/modules/monitoring-workbook.bicep` — a single operational workbook with tabs:

- **Overview:** Request rate, error rate, availability, active jobs
- **Pipeline Performance:** Heatmap of stage × latency, score distribution chart
- **LLM Economics:** Cost per validation, token usage trends, latency by provider/model
- **Queue Health:** Queue depth, wait times, dead-letter trends, worker throughput
- **Errors:** Error trends by type, top exceptions, failed requests drill-down
- **Client Performance:** Web Vitals trends, page load times, browser error rates

### 8.4.3 — Application Map Configuration

- Verify all 4 cloud roles appear correctly
- Configure dependency tracking labels for SQL, Service Bus, Blob Storage, AI Foundry
- Verify cross-component trace correlation works end-to-end

### 8.4.4 — Log Analytics Saved Queries

Create and deploy a set of saved queries for common troubleshooting:

- "Failed validations in last hour" — exceptions correlated with job IDs
- "Slow pipeline stages" — stages exceeding P95 latency
- "LLM errors and retries" — dependency failures to AI Foundry
- "Queue processing delays" — jobs with high queue wait time
- "Dead-letter analysis" — dead-lettered messages with abandon reason
- "Audit trail for job" — GDPR audit events by job ID

### 8.4.5 — Telemetry Cost Management

- Configure daily ingestion cap per environment:
  - Dev: 1 GB/day
  - Test: 2 GB/day
  - Prod: 5 GB/day (review after baseline established)
- Set up cost alert when daily ingestion approaches 80% of cap
- Document dimension cardinality review process (monthly)
- Configure data retention:
  - Dev/test: 30 days (already configured)
  - Prod: 90 days operational + separate audit retention policy

### Deliverables

- `infra/modules/monitoring-alerts.bicep` — all alert rules
- `infra/modules/monitoring-workbook.bicep` — operational workbook
- `infra/modules/monitoring-queries.bicep` — saved Log Analytics queries
- Updated `infra/main.bicep` — wires in new monitoring modules
- Updated environment parameters with alert thresholds and ingestion caps

### Acceptance Criteria

- All alert rules fire correctly in dev environment (verified with synthetic failures)
- Workbook renders with real data from dev environment
- Application Map shows all 4 roles with correct dependency connections
- Telemetry daily cap configured and cost alert active
- All monitoring infrastructure is reproducible via `deploy.sh`

---

## Sprint 8.5 — Validation, Testing & Documentation

**Goal:** Verify the observability stack works end-to-end, doesn't degrade performance, and is documented for the team.

### 8.5.1 — Telemetry Integration Tests

- **Span emission tests:** Verify that pipeline stages, HTTP calls, and DB queries produce spans with expected attributes
- **Metric emission tests:** Verify custom metrics are recorded with correct names, types, and tags
- **Log format tests:** Verify structured JSON logs contain `trace_id`, `span_id`, `request_id`
- **PII scrubbing tests:** Verify that known PII inputs (emails, phone numbers, filenames) never appear in exported telemetry
- **Sampling tests:** Verify errors are never sampled out; high-volume requests respect sampling config
- Use `InMemorySpanExporter` / `InMemoryMetricReader` for unit tests (no App Insights dependency needed)

### 8.5.2 — CI/CD Telemetry Smoke Tests

- Post-deploy smoke test: verify App Insights connectivity by checking that the health endpoint response includes `"telemetry": "connected"`
- Add to existing CD workflows (dev/test/prod)
- Fail deployment if App Insights connection string is missing in prod

### 8.5.3 — Performance Validation

- Run existing load tests with telemetry enabled
- Verify: request latency increase < 5% vs baseline (with telemetry off)
- Verify: no memory leaks from telemetry SDK under sustained load
- Document baseline telemetry overhead

### 8.5.4 — Documentation

Update `docs/observability.md` (created in 8.1) with:

- **Telemetry contract** — metric names, attribute keys, PII rules
- **Architecture diagram** — data flow from app → OTel SDK → Azure Monitor
- **Runbook: Troubleshooting with App Insights** — how to find failed requests, trace a job end-to-end, investigate queue issues
- **Custom metrics reference** — what each metric measures, expected ranges, alert thresholds
- **Alert response procedures** — what each alert means, who to notify, escalation path
- **Cost management** — sampling strategy, daily cap tuning, dimension review

### Acceptance Criteria

- All telemetry tests pass in CI
- Post-deploy smoke test validates App Insights connectivity
- Performance overhead documented and within budget (< 5% latency increase)
- `docs/observability.md` is complete and reviewed
- Team can follow the runbook to trace a failed validation end-to-end

---

## Sprint Dependencies

```
8.1 (Contract + Backend OTel Foundation) ──────► 8.2 (Deep Instrumentation + Metrics)
                                                         │
8.3 (Frontend — can start after 8.1) ───────────────────┤
                                                         ▼
                                                 8.4 (Alerts + Dashboards)
                                                         │
                                                         ▼
                                                 8.5 (Validation + Testing)
```

- **8.1** is the foundation — telemetry contract and backend OTel must be in place first
- **8.2** builds on 8.1 with deeper instrumentation and metrics
- **8.3** can start in parallel with 8.2 (only depends on 8.1 for trace correlation patterns)
- **8.4** requires 8.2 + 8.3 — dashboards and alerts need metrics and roles to exist
- **8.5** is last — validates the complete stack

---

## Research: Approaches Evaluated

### Approach 1: Azure Monitor OpenTelemetry Distro (Recommended)

Use `azure-monitor-opentelemetry` (Python) and `@azure/monitor-opentelemetry` (Node.js) — Microsoft's OTel distributions that bundle auto-instrumentors and the Azure Monitor exporter.

**Pros:** Single package, batteries-included, supported by Microsoft, auto-discovers FastAPI/SQLAlchemy/httpx.
**Cons:** Opinionated — may conflict with manually-added instrumentors (requires care to avoid duplicate spans).

**Decision:** Use the distro as the foundation. Add explicit instrumentors only where the distro doesn't cover a dependency. Pin versions carefully.

### Approach 2: Raw OTel SDK + Azure Monitor Exporter (Rejected)

Use `opentelemetry-sdk` + individual instrumentors + `azure-monitor-opentelemetry-exporter` manually.

**Pros:** Full control over every instrumentor.
**Cons:** Significant boilerplate, easy to misconfigure, more packages to maintain.

**Decision:** Rejected — the distro provides a better developer experience with less risk of misconfiguration.

### Approach 3: Application Insights Classic SDK (Rejected)

Use the older `applicationinsights` Python SDK (non-OTel).

**Pros:** Mature, well-documented.
**Cons:** Deprecated, not OTel-based, no vendor portability, limited auto-instrumentation.

**Decision:** Rejected — project requires OTel-native instrumentation per architecture decision #14.

### Approach 4: Browser SDK — `@microsoft/applicationinsights-web` (Recommended for Client)

For browser-side telemetry in the Next.js app.

**Pros:** Purpose-built for browsers, handles page views, route tracking, unhandled errors, Web Vitals integration, lightweight.
**Cons:** Not OTel-native (App Insights SDK), separate from server-side OTel.

**Decision:** Adopted for browser. The Node.js OTel distro handles server-side. Two SDKs, two runtimes — this is the correct pattern for Next.js App Router.

### Approach 5: Grafana / Prometheus Stack (Deferred)

Self-hosted observability with Grafana, Prometheus, Jaeger/Tempo.

**Pros:** Full ownership, powerful dashboarding, no per-GB cost.
**Cons:** Operational overhead (running/maintaining infrastructure), not aligned with existing Azure-native approach.

**Decision:** Deferred. Azure Monitor is the chosen platform per Decision #14. OTel instrumentation is vendor-portable — migrating exporters later is straightforward if needed.

---

## Phase 8 Exit Criteria

- [ ] Structured JSON logging with trace context on all backend log records
- [ ] Distributed traces visible end-to-end: browser → frontend server → API → worker → dependencies
- [ ] Application Map shows all 4 cloud roles with correct dependency connections
- [ ] Custom business metrics (validation count, duration, score, LLM cost) visible in Metrics Explorer
- [ ] Worker/queue telemetry: processing time, queue wait, dead-letter tracking
- [ ] Frontend: page views, Web Vitals, client errors, custom events captured
- [ ] GDPR audit events persisted in SQL with sanitised copies in App Insights
- [ ] Alert rules deployed and verified (error rate, latency, queue depth, cost, silence)
- [ ] Operational workbook deployed with pipeline performance, LLM economics, queue health
- [ ] PII scrubbing verified — no personal data in any telemetry channel
- [ ] Telemetry overhead < 5% request latency increase
- [ ] `docs/observability.md` complete with runbook, metrics reference, alert procedures
- [ ] All telemetry tests passing in CI

---

## Deferred to Future Phases

| Item | Description | Rationale |
|------|-------------|-----------|
| **Grafana/Prometheus** | Self-hosted observability stack | Azure Monitor is primary; OTel instrumentation is portable if needed later |
| **Synthetic monitoring** | Multi-region availability tests | Requires prod traffic patterns to design meaningful probes |
| **AI-assisted anomaly detection** | Smart Detection / ML-based alerting | Need baseline data (≥30 days) before anomaly detection is useful |
| **Custom Availability Tests** | Scripted multi-step user flow tests | Depends on frontend feature completeness |
| **Real User Monitoring (RUM) deep** | Session replay, click heatmaps | Privacy implications need review; beyond MVP observability |
| **Cost allocation tags** | Per-customer / per-feature cost attribution | No multi-tenant architecture yet |
| **OpenTelemetry Collector** | Dedicated OTel Collector sidecar/gateway | Not needed at current scale; direct SDK export is sufficient |
