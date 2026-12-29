# ATS CV Validator — Deployment Guide

> **Scope:** MVP (Phase 0 + Phase 1)
> **Azure resource auth:** Managed Identity where configured. API job access uses
> per-job bearer tokens, not Azure Managed Identity.
>
> **Before SQL-backed deployment:** Run `uv run alembic upgrade head` from
> `backend/` with the target SQL connection settings and migration permissions.
> Jobs created before per-job tokens cannot be accessed through the API. This
> guide contains historical deployment examples; review the current
> [privacy and hosting limitations](../README.md#current-limitations-and-privacy)
> and verify each deployment before use with sensitive data.

---

## Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [Local Development (No Azure Required)](#2-local-development-no-azure-required)
3. [Local Development with Azure Simulators](#3-local-development-with-azure-simulators)
4. [Azure Deployment — Dev Environment](#4-azure-deployment--dev-environment)
5. [Azure Deployment — Test & Prod](#5-azure-deployment--test--prod)
6. [GitHub Actions CI/CD Setup](#6-github-actions-cicd-setup)
7. [Configuration Reference](#7-configuration-reference)
8. [Verification & Troubleshooting](#8-verification--troubleshooting)

---

## 1. Prerequisites

### Tools Required

| Tool | Version | Install |
|------|---------|---------|
| Python | 3.13+ | [python.org](https://www.python.org/downloads/) |
| uv | Latest | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| Docker | 24+ | [docker.com](https://docs.docker.com/get-docker/) |
| Azure CLI | 2.60+ | `brew install azure-cli` or [docs](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli) |
| Bicep CLI | Latest | Bundled with Azure CLI (`az bicep install`) |
| Git | 2.40+ | [git-scm.com](https://git-scm.com/) |

### Azure Requirements (for cloud deployment only)

- Azure subscription with Owner or Contributor + User Access Administrator role
- Microsoft Entra ID (Azure AD) tenant
- Permissions to create: Resource Groups, Container Apps, Azure SQL, Storage Accounts, Service Bus, AI Services, Key Vault, Managed Identities, Role Assignments
- Region: `uksouth` (default — configurable)

---

## 2. Local Development (No Azure Required)

The fastest way to start developing. Runs the API locally with in-memory storage — no Docker, no Azure services needed.

### Setup

```bash
# Clone the repo
git clone https://github.com/azebro/ats-checker.git
cd ats-checker/backend

# Install dependencies
uv sync --dev

# Verify installation
uv run python -c "from ats_checker.api.app import app; print('OK')"
```

### Run the API

```bash
# Start the dev server with hot reload
make dev
# or equivalently:
uv run uvicorn ats_checker.api.app:app --reload --host 0.0.0.0 --port 8000
```

### Test it

```bash
# In another terminal:
curl http://localhost:8000/api/v1/health
# → {"status":"healthy","version":"0.1.0"}

# Upload a test CV (use a real PDF or DOCX)
curl -X POST http://localhost:8000/api/v1/cv/validate \
  -F "file=@tests/fixtures/cvs/uk_standard_01.txt;filename=cv.docx"
```

### Run Tests

```bash
make test              # Unit tests only
make test-unit         # Same as above
make coverage          # With coverage report
make lint              # ruff check + format
make typecheck         # mypy --strict
```

### Limitations in Local Mode

- No Blob Storage — files processed in-memory only
- No Service Bus — jobs run synchronously
- No Azure SQL — job state stored in-memory (lost on restart)
- No Azure OpenAI — LLM extraction skipped; fallback extractors used
- ✅ Full pipeline still works: triage → layout → extraction → scoring → report

---

## 3. Local Development with Azure Simulators

Uses Docker Compose with local simulators for Azure services. Closer to production but still runs locally.

### Services

| Service | Simulator | Port |
|---------|-----------|------|
| API | FastAPI (hot reload) | 8000 |
| SQL Server | `mcr.microsoft.com/mssql/server:2022-latest` | 1433 |
| Blob Storage + Queue | [Azurite](https://learn.microsoft.com/en-us/azure/storage/common/storage-use-azurite) | 10000, 10001 |

### Update docker-compose.yml

The existing `docker-compose.yml` needs updating to match the new managed-identity config. Replace it:

```yaml
# backend/docker-compose.yml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    command: uv run uvicorn ats_checker.api.app:app --host 0.0.0.0 --port 8000 --reload
    environment:
      ENVIRONMENT: dev
      API_HOST: 0.0.0.0
      API_PORT: "8000"
      # Local dev — these are resource names, not secrets
      SQL_SERVER_FQDN: sqlserver
      SQL_DATABASE_NAME: ats_checker
      STORAGE_ACCOUNT_NAME: devstoreaccount1
      BLOB_CONTAINER_NAME: cv-uploads
      SERVICE_BUS_NAMESPACE: ""       # Not available in Azurite
      AZURE_OPENAI_ENDPOINT: ""       # Optional — LLM extraction skipped if empty
      AI_SEARCH_ENDPOINT: ""          # Optional — taxonomy lookup skipped if empty
    ports:
      - "8000:8000"
    volumes:
      - ./src:/app/src
      - ./tests:/app/tests
    depends_on:
      sqlserver:
        condition: service_healthy
      azurite:
        condition: service_started

  sqlserver:
    image: mcr.microsoft.com/mssql/server:2022-latest
    env_file:
      - .env
    environment:
      ACCEPT_EULA: "Y"
    ports:
      - "1433:1433"
    healthcheck:
      test: /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P "${MSSQL_SA_PASSWORD}" -Q "SELECT 1" -C -b
      interval: 10s
      timeout: 5s
      retries: 5

# Create a .env file from the template before first run:
#   cp .env.example .env

  azurite:
    image: mcr.microsoft.com/azure-storage/azurite
    command: azurite --blobHost 0.0.0.0 --queueHost 0.0.0.0 --tableHost 0.0.0.0
    ports:
      - "10000:10000"  # Blob
      - "10001:10001"  # Queue
      - "10002:10002"  # Table
```

> **Note:** SQL Server in Docker uses SA password for local dev only. In Azure, all auth is via Managed Identity with Entra-only authentication — no passwords exist.

### Run

```bash
cd backend
docker compose up --build

# In another terminal:
curl http://localhost:8000/api/v1/health
```

### Connect to Local Blob Storage (Azurite)

Use Azure Storage Explorer or the Azure CLI:

```bash
# Create the uploads container in Azurite
az storage container create \
  --name cv-uploads \
  --connection-string "DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw==;BlobEndpoint=http://127.0.0.1:10000/devstoreaccount1;"
```

### Connect to Local SQL Server

```bash
# Using sqlcmd (install: brew install sqlcmd or apt-get install mssql-tools)
# Password is from your .env file (see .env.example)
source .env
sqlcmd -S localhost,1433 -U sa -P "$MSSQL_SA_PASSWORD" -d master \
  -Q "CREATE DATABASE ats_checker"
```

---

## 4. Azure Deployment — Dev Environment

### Deploy Script (Recommended)

The deploy scripts automate the full deployment workflow including validation, infrastructure, image builds, and health checks.

```bash
# Backend: infrastructure + API + worker
cd infra
./deploy.sh dev                    # Full deploy (build images)
./deploy.sh dev --skip-build       # Deploy infra only (images must exist)
./deploy.sh dev --force-build      # Force rebuild even if images exist

# Frontend: build + deploy to Container Apps
./deploy-frontend.sh dev           # Build + deploy frontend
./deploy-frontend.sh dev --skip-build   # Deploy only (image must exist)
./deploy-frontend.sh dev --force-build  # Force rebuild
```

> **Windows note:** Use Git Bash, not WSL. The scripts use `az` CLI which is a Windows binary:
> ```powershell
> & "C:\Program Files\Git\bin\bash.exe" -c "cd 'd:/Github/ats-checker/infra' && ./deploy.sh dev"
> ```

### Manual Deployment (Step by Step)

### Step 1: Authenticate

```bash
# Log in to Azure
az login

# Set your subscription
az account set --subscription "<your-subscription-id>"

# Verify
az account show --query "{name:name, id:id}" -o table
```

### Step 2: Create the Resource Group

```bash
az group create \
  --name rg-ats-checker-dev \
  --location uksouth \
  --tags project=ats-checker environment=dev
```

### Step 3: Review Parameters

Open `infra/parameters/dev.bicepparam` and review the defaults:

```bicep
param environment = 'dev'
param location = 'uksouth'

param containerRegistrySku = 'Basic'       # Basic tier for dev
param sqlDatabaseSku = 'S0'               # 10 DTU — sufficient for dev
param storageSku = 'LRS'                  # Locally redundant — cheapest
param aiSearchSku = 'free'                # Free tier — 1 index limit
param serviceBusSku = 'Basic'             # Basic queues
param gpuMode = 'aci-shared'              # On-demand GPU container

param apiCpu = '0.25'                     # 0.25 vCPU per API replica
param apiMemory = '0.5Gi'                 # 512 MB per API replica
param workerCpu = '0.5'                   # 0.5 vCPU per worker replica
param workerMemory = '1Gi'               # 1 GB per worker replica
param apiMinReplicas = 1
param apiMaxReplicas = 2
param workerMinReplicas = 0               # Scale to zero when idle
param workerMaxReplicas = 3
```

**Parameter Descriptions:**

| Parameter | What it controls | Guidance |
|-----------|-----------------|----------|
| `containerRegistrySku` | ACR tier — Basic/Standard/Premium | Basic for dev. Premium needed for private endpoints and retention policies |
| `sqlDatabaseSku` | SQL DB performance — S0/S1/S2 | S0 (10 DTU) for dev/test. S1+ for prod |
| `storageSku` | Blob redundancy — LRS/GRS | LRS for dev. GRS for prod (geo-redundant) |
| `aiSearchSku` | Search tier — free/basic/standard | Free for dev (limited). Basic for prod |
| `serviceBusSku` | Queue tier — Basic/Standard/Premium | Basic for dev. Standard for prod (topics, DLQ) |
| `gpuMode` | GPU strategy — aci-shared/vm-dedicated | ACI on-demand for dev. Dedicated VM for prod |
| `apiCpu`/`apiMemory` | API container resources | 0.25 vCPU / 0.5Gi for dev. 1 vCPU / 2Gi for prod |
| `workerCpu`/`workerMemory` | Worker container resources | 0.5 vCPU / 1Gi for dev. 2 vCPU / 4Gi for prod |
| `apiMinReplicas` | Min API instances | 1 for dev. 2+ for prod (availability) |
| `workerMinReplicas` | Min worker instances | 0 for dev (scale-to-zero). 1+ for prod |

### Step 4: Deploy Infrastructure and Build Images

The deployment has two modes for container images:

**Option A — Automated ACR build (recommended):** Pass `sourceUrl` to build images as part of the deployment. ACR builds the Docker images remotely — no local Docker required.

```bash
# Validate first (dry run)
az deployment group validate \
  --resource-group rg-ats-checker-dev \
  --template-file infra/main.bicep \
  --parameters infra/parameters/dev.bicepparam

# Deploy with automated image build from GitHub source (takes ~15-20 minutes)
az deployment group create \
  --resource-group rg-ats-checker-dev \
  --template-file infra/main.bicep \
  --parameters infra/parameters/dev.bicepparam \
  --parameters sourceUrl='https://github.com/azebro/ats-checker/archive/refs/heads/main.tar.gz' \
  --name ats-deploy-dev-$(date +%Y%m%d%H%M)
```

To force a rebuild on subsequent deployments (even if the image tag already exists):

```bash
az deployment group create \
  --resource-group rg-ats-checker-dev \
  --template-file infra/main.bicep \
  --parameters infra/parameters/dev.bicepparam \
  --parameters sourceUrl='https://github.com/azebro/ats-checker/archive/refs/heads/main.tar.gz' \
               forceRebuildToken=$(date +%s) \
  --name ats-deploy-dev-$(date +%Y%m%d%H%M)
```

**Option B — Manual image push:** Deploy infrastructure first (omit `sourceUrl`), then build and push images locally.

```bash
# Deploy infrastructure only (Container Apps will fail to start — this is expected)
az deployment group create \
  --resource-group rg-ats-checker-dev \
  --template-file infra/main.bicep \
  --parameters infra/parameters/dev.bicepparam \
  --name ats-deploy-dev-$(date +%Y%m%d%H%M)

# Then build and push images manually — see Step 7 (Alternative)
```

### Step 5: Capture Outputs

```bash
# Get deployment outputs
az deployment group show \
  --resource-group rg-ats-checker-dev \
  --name <deployment-name> \
  --query properties.outputs.connectionDetails.value \
  -o json
```

This outputs the resource names and endpoints you'll need:

```json
{
  "apiUrl": "https://ats-api-dev.kindocean-xxxxx.uksouth.azurecontainerapps.io",
  "sqlServerFqdn": "ats-sql-dev-xxxxx.database.windows.net",
  "sqlDatabaseName": "ats-db-dev",
  "storageAccount": "atsstgdevxxxxxx",
  "blobContainer": "uploads",
  "searchEndpoint": "https://ats-search-dev-xxxxx.search.windows.net",
  "aiFoundryEndpoint": "https://ats-ai-dev-xxxxx.cognitiveservices.azure.com",
  "keyVaultUri": "https://ats-kv-dev-xxxxx.vault.azure.net",
  "serviceBusNamespace": "ats-sb-dev-xxxxx.servicebus.windows.net",
  "serviceBusQueue": "cv-validation-jobs"
}
```

### Step 6: Deploy the Azure OpenAI Model

Azure AI Foundry requires manual model deployment:

```bash
# Get the AI Foundry account name
AI_ACCOUNT=$(az deployment group show \
  --resource-group rg-ats-checker-dev \
  --name <deployment-name> \
  --query properties.outputs.resourceIds.value.aiFoundry -o tsv)

# Deploy a model (e.g., gpt-4o)
az cognitiveservices account deployment create \
  --name <ai-foundry-name> \
  --resource-group rg-ats-checker-dev \
  --deployment-name gpt-4o \
  --model-name gpt-4o \
  --model-version "2024-08-06" \
  --model-format OpenAI \
  --sku-name Standard \
  --sku-capacity 10
```

### Step 7: Build and Push Container Images (Alternative)

> Skip this step if you used Option A in Step 4 — images were built automatically via ACR.

If you deployed without `sourceUrl`, build and push images manually. Both the API and worker apps pull from ACR.

```bash
# Get ACR name and login server
ACR_NAME=$(az acr list --resource-group rg-ats-checker-dev --query "[0].name" -o tsv)
ACR_LOGIN_SERVER=$(az acr show --name $ACR_NAME --query loginServer -o tsv)

# Log in to ACR (uses Azure AD token — no password)
az acr login --name $ACR_NAME

# Build the image
cd backend
docker build -t ${ACR_LOGIN_SERVER}/ats-api:latest .

# Tag for worker (same image, different repository name)
docker tag ${ACR_LOGIN_SERVER}/ats-api:latest ${ACR_LOGIN_SERVER}/ats-worker:latest

# Push both images
docker push ${ACR_LOGIN_SERVER}/ats-api:latest
docker push ${ACR_LOGIN_SERVER}/ats-worker:latest
```

> **Note:** The API and worker currently share the same Docker image. The worker will use a different entrypoint once the async Service Bus consumer is implemented.

### Step 8: Re-deploy to Start Container Apps (Alternative)

> Skip this step if you used Option A in Step 4.

The initial infrastructure-only deployment creates the Container Apps environment but the apps fail to start because no images exist yet. After pushing images manually, re-run the deployment:

```bash
az deployment group create \
  --resource-group rg-ats-checker-dev \
  --template-file infra/main.bicep \
  --parameters infra/parameters/dev.bicepparam \
  --name ats-deploy-dev-$(date +%Y%m%d%H%M)
```

This is idempotent — it updates the Container Apps to pull the newly pushed images while leaving all other resources unchanged.

### Step 9: Deploy the Frontend

The frontend (React/Next.js) runs as a separate Container App. It proxies API requests to the backend via a server-side API route handler to avoid CORS issues and build-time environment variable limitations.

```bash
# Using the deploy script:
cd infra
./deploy-frontend.sh dev

# Or manually:
# 1. Build the frontend image
az acr build --registry $ACR_NAME \
  --image ats-frontend:latest \
  --file frontend/Dockerfile \
  frontend/ --no-logs

# 2. Create the Container App
az containerapp create \
  --name ats-frontend-dev \
  --resource-group rg-ats-checker-dev \
  --environment ats-cae-dev \
  --image ${ACR_LOGIN_SERVER}/ats-frontend:latest \
  --target-port 3000 \
  --ingress external \
  --min-replicas 1 --max-replicas 3 \
  --cpu 0.25 --memory 0.5Gi \
  --env-vars "API_URL=${API_URL}" "NODE_ENV=production" "HOSTNAME=0.0.0.0" \
  --registry-server $ACR_LOGIN_SERVER \
  --registry-identity $MANAGED_IDENTITY_RESOURCE_ID
```

> **Architecture note:** The frontend uses a Next.js API route handler (`/api/[...path]`) that reads `API_URL` at runtime and proxies all `/api/*` requests to the backend. This avoids `NEXT_PUBLIC_` build-time env var issues and eliminates CORS.

### Step 10: Verify Deployment

```bash
# Get the API URL
API_URL=$(az deployment group show \
  --resource-group rg-ats-checker-dev \
  --name <deployment-name> \
  --query properties.outputs.connectionDetails.value.apiUrl -o tsv)

# Health check
curl ${API_URL}/api/v1/health
# → {"status":"healthy","version":"0.1.0"}

# Readiness check
curl ${API_URL}/api/v1/health/ready

# Upload a CV
curl -X POST ${API_URL}/api/v1/cv/validate \
  -F "file=@backend/tests/fixtures/cvs/uk_standard_01.txt;filename=cv.docx"
```

---

## 5. Azure Deployment — Test & Prod

### Test Environment

```bash
# Create resource group
az group create --name rg-ats-checker-test --location uksouth \
  --tags project=ats-checker environment=test

# Deploy (uses test parameters — same modules, slightly larger SKUs)
az deployment group create \
  --resource-group rg-ats-checker-test \
  --template-file infra/main.bicep \
  --parameters infra/parameters/test.bicepparam \
  --name ats-deploy-test-$(date +%Y%m%d%H%M)
```

### Production Environment

```bash
# Create resource group
az group create --name rg-ats-checker-prod --location uksouth \
  --tags project=ats-checker environment=prod

# Deploy (uses prod parameters — larger SKUs, GRS storage, dedicated GPU)
az deployment group create \
  --resource-group rg-ats-checker-prod \
  --template-file infra/main.bicep \
  --parameters infra/parameters/prod.bicepparam \
  --name ats-deploy-prod-$(date +%Y%m%d%H%M)
```

### Environment Comparison

| Resource | Dev | Test | Prod |
|----------|-----|------|------|
| Container Apps (API) | 0.25 vCPU / 0.5 Gi | 0.5 vCPU / 1 Gi | 1 vCPU / 2 Gi |
| Container Apps (Worker) | 0.5 vCPU / 1 Gi | 1 vCPU / 2 Gi | 2 vCPU / 4 Gi |
| API replicas | 1–2 | 1–2 | 2–5 |
| Worker replicas | 0–3 | 0–4 | 1–10 |
| Azure SQL | S0 (10 DTU) | S0 (10 DTU) | S1 (20 DTU) |
| Blob Storage | LRS | LRS | GRS |
| AI Search | Free | Free | Basic |
| Service Bus | Basic | Basic | Standard |
| GPU | Shared ACI | Shared ACI | Dedicated NC-series |

---

## 6. GitHub Actions CI/CD Setup

### Step 1: Create Azure Service Principal for OIDC

```bash
# Create an app registration for GitHub Actions
az ad app create --display-name "github-ats-checker-deploy"

# Get the app ID
APP_ID=$(az ad app list --display-name "github-ats-checker-deploy" --query "[0].appId" -o tsv)

# Create a service principal
az ad sp create --id $APP_ID

# Get the object ID
SP_OBJECT_ID=$(az ad sp show --id $APP_ID --query id -o tsv)

# Add federated credential for GitHub Actions (main branch)
az ad app federated-credential create --id $APP_ID --parameters '{
  "name": "github-main",
  "issuer": "https://token.actions.githubusercontent.com",
  "subject": "repo:azebro/ats-checker:ref:refs/heads/main",
  "audiences": ["api://AzureADTokenExchange"]
}'

# Add federated credential for each environment
for ENV in dev test production; do
  az ad app federated-credential create --id $APP_ID --parameters "{
    \"name\": \"github-env-${ENV}\",
    \"issuer\": \"https://token.actions.githubusercontent.com\",
    \"subject\": \"repo:azebro/ats-checker:environment:${ENV}\",
    \"audiences\": [\"api://AzureADTokenExchange\"]
  }"
done

# Grant Contributor role on each resource group
for RG in rg-ats-checker-dev rg-ats-checker-test rg-ats-checker-prod; do
  az role assignment create \
    --assignee $SP_OBJECT_ID \
    --role Contributor \
    --scope "/subscriptions/<subscription-id>/resourceGroups/${RG}"
done
```

### Step 2: Configure GitHub Repository Variables

Go to **Settings → Environments** in the GitHub repo. Create environments: `dev`, `test`, `production`.

For **each environment**, set these **variables** (not secrets — no secrets needed with OIDC):

| Variable | Value | Example |
|----------|-------|---------|
| `AZURE_CLIENT_ID` | App registration client ID | `12345678-1234-1234-1234-123456789abc` |
| `AZURE_TENANT_ID` | Azure AD tenant ID | `87654321-4321-4321-4321-cba987654321` |
| `AZURE_SUBSCRIPTION_ID` | Azure subscription ID | `abcdef12-3456-7890-abcd-ef1234567890` |
| `ACR_NAME` | ACR resource name | `atsacrdevxxxxxx` |
| `ACR_LOGIN_SERVER` | ACR login server | `atsacrdevxxxxxx.azurecr.io` |
| `CONTAINER_APP_NAME` | Container App name | `ats-api-dev` |
| `CONTAINER_APP_ENVIRONMENT` | Container Apps environment name | `ats-cae-dev` |
| `AZURE_RESOURCE_GROUP` | Resource group name | `rg-ats-checker-dev` |
| `CONTAINER_APP_URL` | API URL for smoke tests | `https://ats-api-dev.xxxxx.uksouth.azurecontainerapps.io` |

> **Note:** All values come from the deployment outputs (Step 5 of Azure deployment). No secrets are stored in GitHub — authentication uses OIDC federated credentials.

### Step 3: Enable Environment Protection (Prod)

In GitHub **Settings → Environments → production**:
- ✅ Enable **Required reviewers** — add approvers
- ✅ Enable **Wait timer** (optional) — e.g., 5 minutes
- ✅ Restrict deployment branches to `main`

### Workflow Triggers

| Workflow | Trigger | What happens |
|----------|---------|-------------|
| `ci.yml` | PR to main / push to main | Lint → type check → test (≥85% coverage) → Docker build |
| `cd-dev.yml` | CI passes on main | Build → push to ACR → deploy to dev → smoke test |
| `cd-test.yml` | Manual dispatch | Deploy to test → integration + bake-off tests |
| `cd-prod.yml` | Manual dispatch + approval | Deploy to prod → smoke + health check |

---

## 7. Configuration Reference

### Application Environment Variables

All configuration is via environment variables. No `.env` file needed in Azure (Container Apps injects these from the Bicep deployment).

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `ENVIRONMENT` | No | `dev` | `dev` / `test` / `prod` |
| `API_HOST` | No | `0.0.0.0` | Listen address |
| `API_PORT` | No | `8000` | Listen port |
| `LOG_LEVEL` | No | `info` | `debug` / `info` / `warning` / `error` |
| `ALLOWED_ORIGINS` | No | `["*"]` | CORS origins (JSON array) |
| `SQL_SERVER_FQDN` | No* | — | Azure SQL fully qualified domain name |
| `SQL_DATABASE_NAME` | No* | — | Database name |
| `STORAGE_ACCOUNT_NAME` | No* | — | Blob Storage account name |
| `BLOB_CONTAINER_NAME` | No | `cv-uploads` | Blob container for uploads |
| `SERVICE_BUS_NAMESPACE` | No* | — | Service Bus namespace (FQDN) |
| `SERVICE_BUS_QUEUE` | No | `cv-validation-jobs` | Queue name |
| `AZURE_OPENAI_ENDPOINT` | No* | — | Azure OpenAI endpoint URL |
| `AZURE_OPENAI_DEPLOYMENT` | No | `default` | Model deployment name |
| `AI_SEARCH_ENDPOINT` | No* | — | Azure AI Search endpoint URL |
| `KEY_VAULT_URL` | No* | — | Key Vault URI |
| `APP_INSIGHTS_CONNECTION_STRING` | No* | — | Application Insights connection string |

> *These are optional for local dev but required for Azure deployment. The Bicep deployment automatically injects them into Container Apps.

### Authentication Model

| Service | Auth Method | How |
|---------|------------|-----|
| Azure SQL | Entra-only auth | `DefaultAzureCredential` → access token for `database.windows.net` |
| Azure Blob Storage | RBAC | `DefaultAzureCredential` → Storage Blob Data Contributor role |
| Azure Service Bus | RBAC | `DefaultAzureCredential` → Service Bus Sender/Receiver role |
| Azure OpenAI | Entra token | `DefaultAzureCredential` → `cognitiveservices.azure.com` bearer token |
| Azure AI Search | RBAC | `DefaultAzureCredential` → Search Index Data Contributor role |
| Azure Key Vault | RBAC | `DefaultAzureCredential` → Key Vault Secrets User role |
| Azure Container Registry | RBAC | Managed Identity → AcrPull role |
| GitHub → Azure | OIDC federation | Workload identity federation — no secrets stored |

### Bicep Deployment Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `environment` | string | — | `dev` / `test` / `prod` (required) |
| `location` | string | `uksouth` | Azure region |
| `namePrefix` | string | `ats` | Resource naming prefix |
| `containerRegistrySku` | string | `Basic` | ACR tier (Premium required for private endpoints and retention policies) |
| `sqlDatabaseSku` | string | `S0` | SQL performance tier |
| `storageSku` | string | `LRS` | Blob replication |
| `aiSearchSku` | string | `free` | Search tier |
| `serviceBusSku` | string | `Basic` | Queue tier |
| `gpuMode` | string | `aci-shared` | GPU compute strategy |
| `apiCpu` | string | `0.25` | API container vCPU |
| `apiMemory` | string | `0.5Gi` | API container memory |
| `workerCpu` | string | `0.5` | Worker container vCPU |
| `workerMemory` | string | `1Gi` | Worker container memory |
| `apiMinReplicas` | int | `1` | Minimum API instances |
| `apiMaxReplicas` | int | `2` | Maximum API instances |
| `workerMinReplicas` | int | `0` | Minimum worker instances |
| `workerMaxReplicas` | int | `3` | Maximum worker instances |
| `enablePrivateEndpoints` | bool | `true` | Enable VNet private endpoints |
| `vnetAddressSpace` | string | `10.42.0.0/16` | VNet CIDR |
| `sourceUrl` | string | `''` | Source archive URL for ACR build. Empty skips automated builds |
| `forceRebuildToken` | string | `''` | Pass `utcNow()` or timestamp to force image rebuild |

---

## 8. Verification & Troubleshooting

### Health Checks

```bash
# Basic health
curl ${API_URL}/api/v1/health
# Expected: {"status":"healthy","version":"0.1.0"}

# Readiness (checks downstream services)
curl ${API_URL}/api/v1/health/ready
# Expected: {"status":"ready"} or {"status":"degraded","issues":["..."]}
```

### End-to-End Test

```bash
# Upload a CV and get a score
curl -X POST ${API_URL}/api/v1/cv/validate \
  -F "file=@test-cv.pdf" \
  -F "jd_text=Senior Software Engineer. Required: Python, AWS, 5+ years. Preferred: React." \
  | python3 -m json.tool
```

Expected response:
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "result": {
    "total_score": 72,
    "mode": "full_score",
    "interpretation_band": "Moderate risk",
    "dimensions": {
      "parseability": {"score": 35, "max_score": 40},
      "section_completeness": {"score": 20, "max_score": 25},
      "keyword_alignment": {"score": 12, "max_score": 25},
      "consistency": {"score": 8, "max_score": 10}
    },
    "binary_checks": [...],
    "recommendations": [...]
  }
}
```

### Common Issues

| Symptom | Cause | Fix |
|---------|-------|-----|
| `AZURE_OPENAI_ENDPOINT is not configured` | No OpenAI endpoint set | Set env var or deploy a model in AI Foundry |
| `DefaultAzureCredential failed` | No Azure identity available | Run `az login` locally, or check managed identity in Container Apps |
| `415 Unsupported Media Type` | Wrong file type uploaded | Only PDF (.pdf) and DOCX (.docx) are accepted |
| `413 Request Entity Too Large` | File exceeds 5MB limit | Reduce file size |
| LLM extraction skipped | OpenAI endpoint not configured | Scoring still works using regex-based extractors as fallback |
| Container Apps not starting | Image not in ACR | Build and push images first (Step 7), then re-deploy (Step 8). Check with `az acr repository list --name <acr>` |
| SQL connection fails | Managed identity not configured as Entra admin | Verify `sqlEntraAdminObjectId` in Bicep deployment |
| `TypeError: Object of type ValueError is not JSON serializable` | Pydantic v2 validation errors contain raw exception objects in `ctx` | Fixed in `handle_validation_error` — ctx values are now stringified |
| Backend returns 404 after rebuild | ACA reuses cached image digest when `latest` tag is unchanged | Force a new revision: `az containerapp update --revision-suffix "v$(date +%s)"` |
| Frontend stuck on "uploading" | `NEXT_PUBLIC_API_URL` is build-time only; runtime env var has no effect | Use the API route proxy pattern (`src/app/api/[...path]/route.ts`) with runtime `API_URL` |
| `ECONNREFUSED ::1:8000` in frontend logs | Frontend proxy hitting localhost instead of backend URL | Set `API_URL` env var on the frontend container to the backend FQDN |
| `--registry-identity must be an identity resource ID` | Git Bash POSIX path conversion mangles Azure resource IDs starting with `/` | Prefix the `az` command with `MSYS_NO_PATHCONV=1` |
| `deploy.sh: $'\r': command not found` | Script has Windows CRLF line endings | Convert to LF: `sed -i 's/\r$//' deploy.sh` |
| Next.js configuration build error | Configuration is invalid for the installed Next.js version | Check `frontend/next.config.mjs` against the installed Next.js documentation |
| Old frontend revision serving traffic | Multiple active revisions with round-robin routing | Deactivate old revisions: `az containerapp revision deactivate --revision <name>` |

### Viewing Logs

```bash
# Container Apps logs
az containerapp logs show \
  --name ats-api-dev \
  --resource-group rg-ats-checker-dev \
  --follow

# Application Insights (queries)
az monitor app-insights query \
  --app <app-insights-name> \
  --resource-group rg-ats-checker-dev \
  --analytics-query "requests | where timestamp > ago(1h) | order by timestamp desc | take 20"
```

### Tearing Down

```bash
# Delete an entire environment
az group delete --name rg-ats-checker-dev --yes --no-wait
```
