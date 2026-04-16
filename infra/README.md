# ATS Checker — Infrastructure

Azure infrastructure (Bicep) and deployment scripts for the ATS CV Validator.

See the [top-level README](../README.md) for the project overview and [`../docs/deployment-guide.md`](../docs/deployment-guide.md) for end-to-end deployment instructions.

## Contents

```
infra/
├── main.bicep                    Subscription-scope orchestrator
├── main.json                     Compiled ARM (for az deployment)
├── parameters/
│   ├── dev.bicepparam
│   ├── test.bicepparam
│   └── prod.bicepparam
├── modules/                      14 Bicep modules
│   ├── acr-build.bicep
│   ├── ai-foundry.bicep
│   ├── ai-model-deployment.bicep
│   ├── ai-search.bicep
│   ├── app-insights.bicep
│   ├── container-apps.bicep      API + Worker
│   ├── container-registry.bicep
│   ├── frontend-app.bicep        Frontend Container App
│   ├── gpu-compute.bicep
│   ├── key-vault.bicep
│   ├── log-analytics.bicep
│   ├── managed-identity.bicep
│   ├── networking.bicep          VNet + 4 subnets + private endpoints
│   ├── service-bus.bicep
│   ├── sql-database.bicep
│   └── storage-account.bicep
├── deploy.sh                     Full environment (infra + build + deploy)
├── deploy-image.sh               Single-container build + deploy (no Bicep)
└── deploy-frontend.sh            Frontend convenience wrapper
```

## Deployment scripts

```bash
# Full environment — infra + all images (Bicep + ACR build + container-app update)
./deploy.sh <dev|test|prod>
./deploy.sh dev --skip-build           # images already in ACR
./deploy.sh dev --force-build          # rebuild even if images exist

# Single container — build + push + update one Container App (no Bicep)
./deploy-image.sh <env> <api|worker|frontend>
./deploy-image.sh dev frontend --skip-build
./deploy-image.sh dev api --tag abc1234     # deploy a specific SHA
./deploy-image.sh dev frontend --local      # build locally (warm Docker cache)

# Frontend convenience wrapper — delegates to deploy-image.sh
./deploy-frontend.sh <env>
./deploy-frontend.sh dev --skip-build
```

`deploy.sh` is an 8-step flow: prerequisites → validate → deploy infra → discover ACR → build → redeploy with images → fetch outputs → health check. `deploy-frontend.sh` is a 6-step variant for the frontend Container App.

## Auth model

**Azure Managed Identity throughout** — no passwords, keys, or connection strings in application code. The deployment scripts assume you are logged in with `az login` and have the correct subscription set.

## Environments

Logical parity across `dev` / `test` / `prod` — same module shape and configuration keys, smaller SKUs and shared GPU in non-prod. Parameters live in `parameters/<env>.bicepparam`.

## CI/CD

GitHub Actions workflows (`.github/workflows/`) call the same scripts:

| Workflow | Trigger | Deploys |
|----------|---------|---------|
| `cd-dev-backend.yml` | push to `main` touching `backend/**` | API + Worker |
| `cd-dev-frontend.yml` | push to `main` touching `frontend/**` | Frontend |
| `cd-dev-infra.yml` | push to `main` touching `infra/**/*.bicep` | Full Bicep |
| `cd-test.yml` / `cd-prod.yml` | manual (`workflow_dispatch`) with `component` input | Selected component |

Shared reusable workflows: `reusable-build-push.yml` (ACR build + GHA cache) and `reusable-deploy-container-app.yml` (Container App update + smoke test).

## Prerequisites

- Azure CLI 2.60+ with `az bicep install`
- Subscription Owner or Contributor + User Access Administrator
- Resource group pre-created (deliberately separate for safety)
- Docker 24+ for local image builds

See [`../docs/deployment-guide.md`](../docs/deployment-guide.md) §1 for the complete prerequisites checklist.
