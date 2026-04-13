# Phase 7: Deployment Streamlining

[← Phase 6: Hardening + Scale](phase-6-hardening.md) | [Overview](00-overview.md)

---

> **Scope:** Eliminate the ~20-minute bug-fix-to-test cycle by enabling independent, targeted deployments of individual containers (frontend, API, worker) without redeploying the full stack.

---

## Problem Statement

The current deployment process requires **~20 minutes** from bug fix to test — even for a one-line frontend CSS change — because:

1. **`deploy.sh` redeploys everything:** Bicep template validation → full infrastructure deployment → ACR build → second Bicep deployment → health check. Even with `--skip-build`, the two Bicep deployments take ~12 minutes.
2. **`deploy-frontend.sh` rebuilds via ACR Build:** The frontend image is built remotely on Azure Container Registry, which takes 3–5 minutes plus ~2 minutes for Container App restart + cold start.
3. **CD workflow is all-or-nothing:** `cd-dev.yml` builds a single Docker image and deploys it to both API and Worker Container Apps — there's no path to deploy just the frontend.
4. **No frontend CD workflow exists:** The frontend has no automated deployment pipeline; it relies on the manual `deploy-frontend.sh` script.
5. **No change detection:** Every push to `main` triggers a full rebuild of all containers regardless of what changed.
6. **No image layer caching in ACR Build:** Each `az acr build` starts from scratch — no Docker layer cache between builds.

### Current Timings (Approximate)

| Step | Duration | Notes |
|------|----------|-------|
| Bicep validation | 1 min | Runs every time, even for image-only updates |
| Infrastructure deployment | 8–12 min | Full Bicep deployment, even if nothing changed |
| ACR Build (backend) | 5–10 min | No layer cache; installs all Python deps every time |
| ACR Build (frontend) | 3–5 min | No layer cache; runs full `npm install` + `npm run build` |
| Container App restart | 1–2 min | Cold start after image update |
| Health check wait | 0.5–1 min | Hardcoded sleep + curl |
| **Total (full)** | **~20 min** | |
| **Total (frontend only, manual)** | **~7 min** | Using `deploy-frontend.sh --force-build` |

### Target State

| Scenario | Target | How |
|----------|--------|-----|
| Frontend-only fix | **< 3 min** | Change detection → build frontend image only → update Container App |
| Backend-only fix | **< 5 min** | Change detection → build backend image only → update API + Worker |
| Infra change | **~12 min** | Full Bicep deployment (unavoidable) |
| No-change push | **< 1 min** | Skip everything |

---

## Sprint 7.1 — Independent Container Deployment Commands

**Goal:** Create lightweight deployment scripts that update a single Container App image without running Bicep infrastructure deployments.

### Deliverables

- **`infra/deploy-image.sh <env> <component>`** — A minimal script that:
  - Takes a component name (`frontend`, `api`, `worker`)
  - Builds the image via ACR Build (or local Docker + push)
  - Updates only the target Container App via `az containerapp update --image`
  - Runs a health check against the updated container
  - Skips all Bicep/infrastructure steps entirely
  - Supports `--tag <sha>` for deploying a specific image version
  - Supports `--skip-build` when the image already exists in ACR

- **Update `deploy.sh` and `deploy-frontend.sh`** to use `deploy-image.sh` internally for the build+update step, reducing duplication

### Acceptance Criteria

- `./deploy-image.sh dev frontend` builds and deploys frontend in < 3 min
- `./deploy-image.sh dev api` builds and deploys backend API in < 5 min
- Existing `deploy.sh` still works for full infrastructure deployments
- No regression in any deployment path

---

## Sprint 7.2 — Change-Aware CD Workflows

**Goal:** Split the monolithic `cd-dev.yml` into component-aware workflows that only build and deploy what changed.

### Deliverables

#### Path-Filtered CD Workflows

Replace the single `cd-dev.yml` with:

- **`cd-dev-backend.yml`** — triggers on changes to `backend/**`, builds API + Worker images, deploys both Container Apps
- **`cd-dev-frontend.yml`** — triggers on changes to `frontend/**`, builds frontend image, deploys frontend Container App
- **`cd-dev-infra.yml`** — triggers on changes to `infra/**`, runs full Bicep deployment

Each workflow:
- Uses `paths` filters on the `push` trigger (or `workflow_run` with path filtering via `dorny/paths-filter`)
- Only runs after CI passes (existing `workflow_run` pattern)
- Maintains the existing `concurrency` group to prevent conflicting deploys
- Tags images with both `latest` and commit SHA

#### Shared Reusable Workflows

Extract common steps into reusable workflows (`.github/workflows/reusable-*.yml`):
- `reusable-build-push.yml` — ACR login + Docker buildx + push with configurable context/Dockerfile/tags
- `reusable-deploy-container-app.yml` — Container App image update + smoke test

### Acceptance Criteria

- Frontend-only changes trigger only `cd-dev-frontend.yml`
- Backend-only changes trigger only `cd-dev-backend.yml`
- Infrastructure changes trigger `cd-dev-infra.yml`
- Mixed changes trigger the appropriate subset of workflows
- `cd-test.yml` and `cd-prod.yml` updated to accept a `component` input (frontend/backend/all)

---

## Sprint 7.3 — Docker Build Acceleration

**Goal:** Reduce container image build times by 50%+ through layer caching and build optimization.

### Deliverables

#### ACR Build Caching

- Enable Docker BuildKit cache export/import in ACR Build tasks using `--cache-from` / `--cache-to` with ACR cache
- Alternative: switch from `az acr build` to GitHub Actions Docker buildx with `cache-from: type=gha` (GitHub Actions cache) — this is faster and more reliable

#### Dockerfile Optimizations

- **Backend Dockerfile:**
  - Split `pyproject.toml` + `uv.lock` copy from source copy (already done, but verify cache effectiveness)
  - Pre-install ODBC driver in a separate cached layer
  - Consider multi-stage with a `deps` layer that only rebuilds when `uv.lock` changes

- **Frontend Dockerfile:**
  - Copy `package.json` + `package-lock.json` before source (partially done)
  - Add `package-lock.json` to the COPY step (currently only `package.json` is copied)
  - Use `npm ci` instead of `npm install` for deterministic, faster installs
  - Set `NEXT_TELEMETRY_DISABLED=1` to avoid telemetry during build

#### Local Build Option

- Add `--local` flag to `deploy-image.sh` that builds locally via Docker and pushes to ACR (faster for iterative development with warm layer cache)

### Acceptance Criteria

- Incremental backend build (source change only, deps unchanged): < 3 min
- Incremental frontend build (source change only, deps unchanged): < 2 min
- Full cold build times no worse than current
- Layer cache hit rate > 80% for typical code changes

---

## Sprint 7.4 — Dev Inner-Loop: Hot Reload Without Deploy

**Goal:** For the fastest iteration during active development, support hot-reload patterns that bypass container builds entirely.

### Deliverables

- **`docker-compose.dev.yml`** — Development compose file with:
  - Frontend: volume-mount `frontend/src` into the container, enable Next.js hot reload
  - Backend: volume-mount `backend/src` into the container, enable uvicorn `--reload`
  - Both services connected to a shared network
  - `.env.dev` template with local Azure resource connection strings

- **`npm run dev:proxy`** — Frontend dev server with API proxy to remote Azure backend (for frontend-only development without running backend locally)

- **Documentation:** `docs/dev-workflow.md` explaining:
  - When to use local hot-reload (most bug fixes)
  - When to use `deploy-image.sh` (testing in Azure, container-specific issues)
  - When to use `deploy.sh` (infrastructure changes)

### Acceptance Criteria

- Frontend hot-reload reflects changes in < 2 seconds
- Backend hot-reload reflects changes in < 5 seconds
- Developers can work on frontend without running backend locally
- Dev workflow documented with clear decision tree

---

## Sprint Dependencies

```
7.1 (deploy-image.sh) ──────────────────┐
                                        ▼
7.2 (Change-Aware CD) ──────────► 7.3 (Build Acceleration)
                                        │
7.4 (Hot Reload)                        │
     (independent)                      ▼
                                   All complete
```

- 7.1 is the foundation — provides the single-container deploy capability
- 7.2 builds on 7.1 to automate change detection in CI/CD
- 7.3 optimizes build speed and can start after 7.2 (uses same workflow structure)
- 7.4 is independent — purely local development concern

---

## Research: Approaches Evaluated

### Approach 1: Path-Filtered GitHub Actions (Recommended — Sprint 7.2)

GitHub Actions supports `paths` filters natively:

```yaml
on:
  push:
    branches: [main]
    paths:
      - 'frontend/**'
```

**Pros:** Native, no extra tooling, simple to understand, battle-tested.
**Cons:** `workflow_run` trigger doesn't propagate path info — need `dorny/paths-filter` action or separate per-component workflows.

**Decision:** Use separate per-component workflows. Cleaner than trying to make one workflow conditionally skip jobs.

### Approach 2: `az containerapp update --image` for Fast Deploys (Recommended — Sprint 7.1)

Instead of running a full Bicep deployment to update a container image:

```bash
az containerapp update \
  --name ats-frontend-dev \
  --resource-group rg-ats-checker-dev \
  --image acrname.azurecr.io/ats-frontend:abc123
```

**Pros:** ~30 seconds vs ~10 minutes for Bicep. No infrastructure churn.
**Cons:** Won't pick up infrastructure changes (env vars, scaling rules). That's fine — infra changes get their own workflow.

**Decision:** Use for image-only updates. Infrastructure changes use full Bicep deploy.

### Approach 3: GitHub Actions Cache for Docker Layers (Recommended — Sprint 7.3)

```yaml
- uses: docker/build-push-action@v6
  with:
    cache-from: type=gha
    cache-to: type=gha,mode=max
```

**Pros:** Dramatic build speedup (~60-70% for incremental). Free with GitHub Actions. No ACR configuration needed.
**Cons:** Cache is per-branch, 10GB limit. Acceptable for this project.

**Decision:** Adopt for all CD workflows. Already using `docker/setup-buildx-action` and `docker/build-push-action` — just need to add cache config.

### Approach 4: Turborepo / Nx for Monorepo Orchestration (Deferred)

Monorepo build orchestrators can provide fine-grained change detection and parallel builds.

**Pros:** Sophisticated change detection, task caching, remote cache sharing.
**Cons:** Heavy dependency for a 2-service monorepo. Path filters are sufficient for our scale.

**Decision:** Defer. Path-filtered workflows provide adequate granularity without the complexity.

### Approach 5: Azure Container Apps Revisions for Blue-Green (Future Consideration)

Container Apps supports multiple revisions with traffic splitting:

```bash
az containerapp revision copy --name ats-frontend-dev ...
az containerapp ingress traffic set --revision-weight latest=100
```

**Pros:** Zero-downtime deploys, instant rollback.
**Cons:** Adds complexity; not needed until production traffic warrants it.

**Decision:** Defer to Phase 8+. Document as a future enhancement.

---

## Phase 7 Exit Criteria

- [ ] `deploy-image.sh` deploys individual containers without infrastructure redeployment
- [ ] Frontend-only changes deploy in < 3 minutes end-to-end
- [ ] Backend-only changes deploy in < 5 minutes end-to-end
- [ ] CD workflows are change-aware — only build/deploy affected components
- [ ] Docker layer caching reduces incremental build times by ≥ 50%
- [ ] Reusable workflow templates eliminate duplication across cd-dev/test/prod
- [ ] Local hot-reload development documented and working
- [ ] No regression in any existing deployment path

---

## Deferred to Future Phases

| Item | Description | Rationale |
|------|-------------|-----------|
| **Blue-green revisions** | Traffic-split Container App revisions for zero-downtime | Not needed until production traffic |
| **Turborepo/Nx** | Monorepo build orchestrator | Overkill for 2-service repo |
| **Preview environments** | Per-PR ephemeral environments | Useful but significant infra cost |
| **Deployment notifications** | Slack/Teams notifications on deploy success/failure | Nice-to-have, not blocking |
