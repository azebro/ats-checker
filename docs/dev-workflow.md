# Development Workflow Guide

This guide explains when and how to use each development and deployment workflow.

---

## Decision Tree

```text
What are you doing?
│
├─ Writing code (most changes)
│   └─ Use: Local hot-reload (docker-compose.dev.yml)
│   └─ Changes reflect in < 2s (frontend) / < 5s (backend)
│
├─ Testing in Azure (container-specific issues, env vars)
│   └─ Use: deploy-image.sh <env> <component>
│   └─ Deploys a single container in 1–3 min
│
├─ Changing infrastructure (Bicep modules, parameters)
│   └─ Use: deploy.sh <env>
│   └─ Full Bicep deployment (~12 min)
│
└─ First-time setup / new environment
    └─ Use: deploy.sh <env> then deploy-frontend.sh <env>
    └─ Creates all resources + deploys containers
```

---

## 1. Local Hot-Reload (Fastest)

For everyday development — code changes reflect immediately without any container rebuild.

```bash
# From the project root
docker compose -f docker-compose.dev.yml up --build
```

This starts:

- **Frontend** at `http://localhost:3000` — Next.js dev server with hot module replacement
- **Backend API** at `http://localhost:8000` — uvicorn with `--reload`
- **SQL Server** at `localhost:1433`
- **Azurite** (Azure Storage emulator) at `localhost:10000–10002`

Source directories are volume-mounted so edits are instantly reflected.

### Frontend-only (no backend)

If you're only working on the frontend and want to use the deployed Azure backend:

```bash
# Set the Azure API URL in frontend/.env.local
echo "NEXT_PUBLIC_API_URL=https://ats-api-dev.<region>.azurecontainerapps.io" > frontend/.env.local

cd frontend && npm run dev
```

---

## 2. Single-Container Deploy (Quick Azure Test)

When you need to test in Azure but only changed one component.

```bash
cd infra

# Deploy just the frontend (< 3 min)
./deploy-image.sh dev frontend

# Deploy just the API (< 5 min)
./deploy-image.sh dev api

# Deploy the worker
./deploy-image.sh dev worker

# Deploy an existing image without rebuilding
./deploy-image.sh dev frontend --skip-build

# Deploy a specific tagged image
./deploy-image.sh dev api --tag abc1234

# Build locally (warm Docker cache) and push
./deploy-image.sh dev frontend --local
```

This skips all Bicep/infrastructure steps and uses `az containerapp update --image` directly.

---

## 3. Full Infrastructure Deploy

Only needed when Bicep templates or parameters change.

```bash
cd infra

# Full deploy (infra + images)
./deploy.sh dev

# Infra-only (images already in ACR)
./deploy.sh dev --skip-build
```

---

## 4. CI/CD Workflows

### Automatic (on push to main)

After CI passes, three component-specific workflows run:

| Workflow | Triggers on | Deploys |
|----------|------------|---------|
| `cd-dev-backend.yml` | `backend/**` changes | API + Worker Container Apps |
| `cd-dev-frontend.yml` | `frontend/**` changes | Frontend Container App |
| `cd-dev-infra.yml` | `infra/**/*.bicep` changes | Full Bicep template |

If no files changed for a component, its workflow skips entirely.

### Manual (test/prod)

```bash
# Deploy only the backend to test
gh workflow run "Deploy Test" -f component=backend -f image_tag=abc1234

# Deploy everything to prod
gh workflow run "Deploy Prod" -f component=all -f image_tag=latest
```

---

## 5. Build Optimisation

All Docker builds use GitHub Actions cache (`cache-from: type=gha`). Incremental builds that only change source code (no dependency changes) are significantly faster:

| Build type | Cold | Incremental (deps cached) |
|-----------|------|---------------------------|
| Backend | ~8 min | ~2 min |
| Frontend | ~4 min | ~1.5 min |

### Dockerfile cache layers

**Backend:** Dependencies install in a separate layer from source copy. Changing only Python source doesn't reinstall packages.

**Frontend:** `package.json` + `package-lock.json` are copied before source. `npm ci` layer is cached unless lock file changes.
