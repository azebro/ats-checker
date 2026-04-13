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
# Step 1: Discover backend API URL
###############################################################################
echo ""
echo "[Step 1] Discovering backend API..."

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

###############################################################################
# Step 2: Build and deploy frontend via deploy-image.sh
###############################################################################
echo ""
echo "[Step 2] Building and deploying frontend..."

DEPLOY_IMAGE_SCRIPT="$SCRIPT_DIR/deploy-image.sh"

# Check if the Container App exists — if not, we need the full create path
EXISTING=$(az containerapp show \
  --name "$FRONTEND_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --query name -o tsv 2>/dev/null || echo "")

if [[ -n "$EXISTING" ]]; then
  # App exists — delegate entirely to deploy-image.sh (handles build + update)
  DEPLOY_ARGS=("$ENV" "frontend")
  if [[ "$SKIP_BUILD" == "true" ]]; then
    DEPLOY_ARGS+=("--skip-build")
  fi
  "$DEPLOY_IMAGE_SCRIPT" "${DEPLOY_ARGS[@]}"
else
  # First deploy — need to build and create the Container App
  echo "  Creating new frontend Container App..."

  # Discover ACR
  ACR_NAME=$(az acr list --resource-group "$RESOURCE_GROUP" --query "[0].name" -o tsv)
  ACR_LOGIN_SERVER=$(az acr show --name "$ACR_NAME" --query loginServer -o tsv)

  # Build image if not skipping
  if [[ "$SKIP_BUILD" != "true" ]]; then
    echo "  Building ${FRONTEND_IMAGE}:${IMAGE_TAG} via ACR Build..."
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
  fi

  # Get managed identity for ACR pull
  IDENTITY_ID=$(az identity list \
    --resource-group "$RESOURCE_GROUP" \
    --query "[0].id" -o tsv 2>/dev/null || echo "")

  CAE_NAME="${NAME_PREFIX}-cae-${ENV}"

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
  echo "  Frontend Container App: CREATED"
fi

###############################################################################
# Step 3: Configure CORS on backend (allow frontend origin)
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
echo "Frontend URL:      $FRONTEND_URL"
echo "Backend API URL:   $API_URL"
echo ""
echo "Next steps:"
echo "  - Open ${FRONTEND_URL} in a browser"
echo "  - If CORS errors occur, update ALLOWED_ORIGINS on the backend"
echo "============================================================"
