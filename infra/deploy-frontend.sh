#!/usr/bin/env bash
# deploy-frontend.sh — Deploy React/Next.js frontend to Azure Container Apps
#
# Usage:
#   ./deploy-frontend.sh dev                # Build + deploy frontend
#   ./deploy-frontend.sh dev --skip-build   # Deploy without rebuilding image
#   ./deploy-frontend.sh dev --force-build  # Force rebuild even if image exists
#
# Prerequisites:
#   - Azure CLI logged in (az login)
#   - Backend already deployed via deploy.sh (ACR, Container Apps Environment must exist)

set -euo pipefail

###############################################################################
# Parse arguments
###############################################################################
ENV="${1:-}"
SKIP_BUILD=false
FORCE_BUILD=false

if [[ -z "$ENV" ]]; then
  echo "Usage: $0 <dev|test|prod> [--skip-build|--force-build]"
  exit 1
fi

shift
while [[ $# -gt 0 ]]; do
  case "$1" in
    --skip-build) SKIP_BUILD=true; shift ;;
    --force-build) FORCE_BUILD=true; shift ;;
    *) echo "Unknown option: $1"; exit 1 ;;
  esac
done

if [[ "$ENV" != "dev" && "$ENV" != "test" && "$ENV" != "prod" ]]; then
  echo "Error: environment must be dev, test, or prod"
  exit 1
fi

###############################################################################
# Configuration
###############################################################################
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
FRONTEND_DIR="$PROJECT_ROOT/frontend"

RESOURCE_GROUP="rg-ats-checker-${ENV}"
FRONTEND_IMAGE="ats-frontend"
IMAGE_TAG="latest"
FRONTEND_APP_NAME="ats-frontend-${ENV}"
NAME_PREFIX="ats"

ENV_UPPER=$(echo "$ENV" | tr '[:lower:]' '[:upper:]')

echo "============================================================"
echo "ATS CV Validator — Frontend ${ENV_UPPER} Deployment"
echo "============================================================"

###############################################################################
# Step 0: Verify prerequisites
###############################################################################
echo ""
echo "[Step 0] Verifying prerequisites..."

if ! command -v az &>/dev/null; then
  echo "Error: Azure CLI (az) is not installed."
  exit 1
fi

if ! az account show &>/dev/null; then
  echo "Error: Not logged in to Azure. Run 'az login' first."
  exit 1
fi

SUBSCRIPTION=$(az account show --query name -o tsv)
echo "  Subscription: $SUBSCRIPTION"

if ! az group show --name "$RESOURCE_GROUP" &>/dev/null; then
  echo "Error: Resource group '$RESOURCE_GROUP' does not exist."
  echo "Deploy backend infrastructure first: ./deploy.sh $ENV"
  exit 1
fi

if [[ ! -d "$FRONTEND_DIR" ]]; then
  echo "Error: Frontend directory not found: $FRONTEND_DIR"
  exit 1
fi
echo "  Prerequisites: PASS"

###############################################################################
# Step 1: Discover existing infrastructure
###############################################################################
echo ""
echo "[Step 1] Discovering infrastructure..."

ACR_NAME=$(az acr list --resource-group "$RESOURCE_GROUP" --query "[0].name" -o tsv)
if [[ -z "$ACR_NAME" ]]; then
  echo "Error: No ACR found in resource group $RESOURCE_GROUP."
  echo "Deploy backend infrastructure first: ./deploy.sh $ENV"
  exit 1
fi
ACR_LOGIN_SERVER=$(az acr show --name "$ACR_NAME" --query loginServer -o tsv)
echo "  ACR: $ACR_LOGIN_SERVER"

CAE_NAME="${NAME_PREFIX}-cae-${ENV}"
CAE_ID=$(az containerapp env show \
  --name "$CAE_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --query id -o tsv 2>/dev/null || echo "")
if [[ -z "$CAE_ID" ]]; then
  echo "Error: Container Apps Environment '$CAE_NAME' not found."
  echo "Deploy backend infrastructure first: ./deploy.sh $ENV"
  exit 1
fi
echo "  Container Apps Environment: $CAE_NAME"

# Get the backend API URL from the existing API container app
API_APP_NAME="${NAME_PREFIX}-api-${ENV}"
API_FQDN=$(az containerapp show \
  --name "$API_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --query "properties.configuration.ingress.fqdn" -o tsv 2>/dev/null || echo "")
if [[ -z "$API_FQDN" ]]; then
  echo "Error: Backend API app '$API_APP_NAME' not found."
  echo "Deploy backend first: ./deploy.sh $ENV"
  exit 1
fi
API_URL="https://${API_FQDN}"
echo "  Backend API URL: $API_URL"

# Get managed identity for ACR pull
IDENTITY_ID=$(az identity list \
  --resource-group "$RESOURCE_GROUP" \
  --query "[0].id" -o tsv 2>/dev/null || echo "")
IDENTITY_CLIENT_ID=$(az identity list \
  --resource-group "$RESOURCE_GROUP" \
  --query "[0].clientId" -o tsv 2>/dev/null || echo "")
if [[ -z "$IDENTITY_ID" ]]; then
  echo "Warning: No managed identity found. ACR pull may fail."
fi
echo "  Managed Identity: ${IDENTITY_CLIENT_ID:-none}"

###############################################################################
# Step 2: Build and push frontend image
###############################################################################
if [[ "$SKIP_BUILD" == "true" ]]; then
  echo ""
  echo "[Step 2] Skipping image build (--skip-build)"
  if ! az acr repository show --name "$ACR_NAME" --image "${FRONTEND_IMAGE}:${IMAGE_TAG}" &>/dev/null; then
    echo "  Warning: ${FRONTEND_IMAGE}:${IMAGE_TAG} not found in ACR."
  fi
else
  echo ""
  echo "[Step 2] Building and pushing frontend image via ACR Build..."

  SHOULD_BUILD=true
  if [[ "$FORCE_BUILD" != "true" ]]; then
    if az acr repository show --name "$ACR_NAME" --image "${FRONTEND_IMAGE}:${IMAGE_TAG}" &>/dev/null; then
      echo "  ${FRONTEND_IMAGE}:${IMAGE_TAG} already exists. Use --force-build to rebuild."
      SHOULD_BUILD=false
    fi
  fi

  if [[ "$SHOULD_BUILD" == "true" ]]; then
    echo "  Building ${FRONTEND_IMAGE}:${IMAGE_TAG} (this takes 3-5 minutes)..."
    az acr build \
      --registry "$ACR_NAME" \
      --image "${FRONTEND_IMAGE}:${IMAGE_TAG}" \
      --file "$FRONTEND_DIR/Dockerfile" \
      "$FRONTEND_DIR" \
      --no-logs 2>&1 || {
        echo "  Build failed. Retrying..."
        az acr build \
          --registry "$ACR_NAME" \
          --image "${FRONTEND_IMAGE}:${IMAGE_TAG}" \
          --file "$FRONTEND_DIR/Dockerfile" \
          "$FRONTEND_DIR" \
          --no-logs
      }
    echo "  ${FRONTEND_IMAGE}:${IMAGE_TAG} — PUSHED"
  fi
fi

# Verify image exists
echo ""
echo "  Verifying image in ACR..."
if az acr repository show --name "$ACR_NAME" --image "${FRONTEND_IMAGE}:${IMAGE_TAG}" &>/dev/null; then
  echo "  ✓ ${FRONTEND_IMAGE}:${IMAGE_TAG}"
else
  echo "  ✗ ${FRONTEND_IMAGE}:${IMAGE_TAG} — MISSING"
  echo "Error: Frontend image not found in ACR."
  exit 1
fi

###############################################################################
# Step 3: Deploy or update frontend Container App
###############################################################################
echo ""
echo "[Step 3] Deploying frontend Container App..."

EXISTING=$(az containerapp show \
  --name "$FRONTEND_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --query name -o tsv 2>/dev/null || echo "")

if [[ -n "$EXISTING" ]]; then
  echo "  Updating existing app '$FRONTEND_APP_NAME'..."
  az containerapp update \
    --name "$FRONTEND_APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --image "${ACR_LOGIN_SERVER}/${FRONTEND_IMAGE}:${IMAGE_TAG}" \
    --set-env-vars \
      "API_URL=${API_URL}" \
      "NODE_ENV=production" \
      "HOSTNAME=0.0.0.0" \
    -o none
else
  echo "  Creating new app '$FRONTEND_APP_NAME'..."

  if [[ -n "$IDENTITY_ID" ]]; then
    MSYS_NO_PATHCONV=1 az containerapp create \
      --name "$FRONTEND_APP_NAME" \
      --resource-group "$RESOURCE_GROUP" \
      --environment "$CAE_NAME" \
      --image "${ACR_LOGIN_SERVER}/${FRONTEND_IMAGE}:${IMAGE_TAG}" \
      --target-port 3000 \
      --ingress external \
      --min-replicas 1 \
      --max-replicas 3 \
      --cpu 0.25 \
      --memory 0.5Gi \
      --env-vars "API_URL=${API_URL}" "NODE_ENV=production" "HOSTNAME=0.0.0.0" \
      --tags "project=ats-checker" "environment=${ENV}" \
      --registry-server "$ACR_LOGIN_SERVER" \
      --registry-identity "$IDENTITY_ID" \
      -o none
  else
    az containerapp create \
      --name "$FRONTEND_APP_NAME" \
      --resource-group "$RESOURCE_GROUP" \
      --environment "$CAE_NAME" \
      --image "${ACR_LOGIN_SERVER}/${FRONTEND_IMAGE}:${IMAGE_TAG}" \
      --target-port 3000 \
      --ingress external \
      --min-replicas 1 \
      --max-replicas 3 \
      --cpu 0.25 \
      --memory 0.5Gi \
      --env-vars "API_URL=${API_URL}" "NODE_ENV=production" "HOSTNAME=0.0.0.0" \
      --tags "project=ats-checker" "environment=${ENV}" \
      -o none
  fi
fi

echo "  Frontend Container App: DEPLOYED"

###############################################################################
# Step 4: Configure CORS on backend (allow frontend origin)
###############################################################################
echo ""
echo "[Step 4] Retrieving frontend URL..."

FRONTEND_FQDN=$(az containerapp show \
  --name "$FRONTEND_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --query "properties.configuration.ingress.fqdn" -o tsv 2>/dev/null || echo "")
FRONTEND_URL="https://${FRONTEND_FQDN}"
echo "  Frontend URL: $FRONTEND_URL"

###############################################################################
# Step 5: Health check
###############################################################################
echo ""
echo "[Step 5] Running health check..."

if [[ -n "$FRONTEND_FQDN" ]]; then
  echo "  Waiting 20s for cold start..."
  sleep 20

  HEALTH_STATUS=$(curl -s -o /dev/null -w "%{http_code}" "$FRONTEND_URL" \
    --connect-timeout 10 --max-time 30 2>/dev/null || echo "000")

  if [[ "$HEALTH_STATUS" == "200" ]]; then
    echo "  Health check: PASS (HTTP 200)"
  else
    echo "  Health check: HTTP $HEALTH_STATUS (container may still be starting)"
    echo "  Try manually: curl $FRONTEND_URL"
  fi
else
  echo "  Skipping health check — frontend URL not available."
fi

###############################################################################
# Summary
###############################################################################
echo ""
echo "============================================================"
echo "Frontend Deployment Complete — ${ENV_UPPER}"
echo "============================================================"
echo "Resource Group:    $RESOURCE_GROUP"
echo "ACR Image:         ${ACR_LOGIN_SERVER}/${FRONTEND_IMAGE}:${IMAGE_TAG}"
echo "Frontend URL:      $FRONTEND_URL"
echo "Backend API URL:   $API_URL"
echo ""
echo "Next steps:"
echo "  - Open ${FRONTEND_URL} in a browser"
echo "  - If CORS errors occur, update ALLOWED_ORIGINS on the backend"
echo "============================================================"
