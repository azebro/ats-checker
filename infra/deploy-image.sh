#!/usr/bin/env bash
# deploy-image.sh — Deploy a single container without infrastructure redeployment
#
# Usage:
#   ./deploy-image.sh dev frontend            # Build + deploy frontend
#   ./deploy-image.sh dev api                  # Build + deploy API
#   ./deploy-image.sh dev worker               # Build + deploy Worker
#   ./deploy-image.sh dev frontend --skip-build  # Deploy existing image
#   ./deploy-image.sh dev api --tag abc123     # Deploy specific image tag
#   ./deploy-image.sh dev api --local          # Build locally + push to ACR
#
# Deploys a single component's container image without running any Bicep/
# infrastructure steps. Typically completes in 1-3 minutes.

set -euo pipefail

###############################################################################
# Parse arguments
###############################################################################
ENV="${1:-}"
COMPONENT="${2:-}"
SKIP_BUILD=false
FORCE_BUILD=false
IMAGE_TAG=""
LOCAL_BUILD=false

if [[ -z "$ENV" || -z "$COMPONENT" ]]; then
  echo "Usage: $0 <dev|test|prod> <frontend|api|worker> [options]"
  echo ""
  echo "Options:"
  echo "  --skip-build     Deploy an existing image (don't build)"
  echo "  --force-build    Force rebuild even if image exists in ACR"
  echo "  --tag <sha>      Use a specific image tag (default: latest)"
  echo "  --local          Build locally with Docker and push to ACR"
  exit 1
fi

shift 2
while [[ $# -gt 0 ]]; do
  case "$1" in
    --skip-build) SKIP_BUILD=true; shift ;;
    --force-build) FORCE_BUILD=true; shift ;;
    --tag) IMAGE_TAG="${2:-}"; shift 2 ;;
    --local) LOCAL_BUILD=true; shift ;;
    *) echo "Unknown option: $1"; exit 1 ;;
  esac
done

# Validate environment
if [[ "$ENV" != "dev" && "$ENV" != "test" && "$ENV" != "prod" ]]; then
  echo "Error: environment must be dev, test, or prod"
  exit 1
fi

# Validate component
if [[ "$COMPONENT" != "frontend" && "$COMPONENT" != "api" && "$COMPONENT" != "worker" ]]; then
  echo "Error: component must be frontend, api, or worker"
  exit 1
fi

###############################################################################
# Configuration
###############################################################################
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
RESOURCE_GROUP="rg-ats-checker-${ENV}"
NAME_PREFIX="ats"

# Map component to image name, container app name, and build context
case "$COMPONENT" in
  frontend)
    IMAGE_NAME="ats-frontend"
    APP_NAME="ats-frontend-${ENV}"
    BUILD_CONTEXT="$PROJECT_ROOT/frontend"
    DOCKERFILE="$PROJECT_ROOT/frontend/Dockerfile"
    HEALTH_PATH="/"
    ;;
  api)
    IMAGE_NAME="ats-api"
    APP_NAME="${NAME_PREFIX}-api-${ENV}"
    BUILD_CONTEXT="$PROJECT_ROOT/backend"
    DOCKERFILE="$PROJECT_ROOT/backend/Dockerfile"
    HEALTH_PATH="/api/v1/health"
    ;;
  worker)
    IMAGE_NAME="ats-worker"
    APP_NAME="${NAME_PREFIX}-worker-${ENV}"
    BUILD_CONTEXT="$PROJECT_ROOT/backend"
    DOCKERFILE="$PROJECT_ROOT/backend/Dockerfile"
    HEALTH_PATH=""
    ;;
esac

# Default tag
if [[ -z "$IMAGE_TAG" ]]; then
  IMAGE_TAG="latest"
fi

ENV_UPPER=$(echo "$ENV" | tr '[:lower:]' '[:upper:]')
COMPONENT_UPPER=$(echo "$COMPONENT" | tr '[:lower:]' '[:upper:]')

echo "============================================================"
echo "Deploy Image — ${COMPONENT_UPPER} → ${ENV_UPPER}"
echo "============================================================"
echo "Component:    $COMPONENT"
echo "App Name:     $APP_NAME"
echo "Image:        ${IMAGE_NAME}:${IMAGE_TAG}"
echo "Skip Build:   $SKIP_BUILD"
echo "Force Build:  $FORCE_BUILD"
echo "Local Build:  $LOCAL_BUILD"
echo "------------------------------------------------------------"

START_TIME=$(date +%s)

###############################################################################
# Step 0: Prerequisites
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
  exit 1
fi

###############################################################################
# Step 1: Discover ACR
###############################################################################
echo ""
echo "[Step 1] Discovering ACR..."

ACR_NAME=$(az acr list --resource-group "$RESOURCE_GROUP" --query "[0].name" -o tsv)
if [[ -z "$ACR_NAME" ]]; then
  echo "Error: No ACR found in resource group $RESOURCE_GROUP"
  exit 1
fi
ACR_LOGIN_SERVER=$(az acr show --name "$ACR_NAME" --query loginServer -o tsv)
echo "  ACR: $ACR_LOGIN_SERVER"

FULL_IMAGE="${ACR_LOGIN_SERVER}/${IMAGE_NAME}:${IMAGE_TAG}"

###############################################################################
# Step 2: Build image
###############################################################################
if [[ "$SKIP_BUILD" == "true" ]]; then
  echo ""
  echo "[Step 2] Skipping build (--skip-build)"

  # Verify image exists
  if ! az acr repository show --name "$ACR_NAME" --image "${IMAGE_NAME}:${IMAGE_TAG}" &>/dev/null; then
    echo "  Error: ${IMAGE_NAME}:${IMAGE_TAG} not found in ACR."
    echo "  Remove --skip-build to build, or specify --tag with an existing tag."
    exit 1
  fi
  echo "  ✓ ${IMAGE_NAME}:${IMAGE_TAG} exists in ACR"

elif [[ "$LOCAL_BUILD" == "true" ]]; then
  echo ""
  echo "[Step 2] Building locally and pushing to ACR..."

  # Log in to ACR for local push
  az acr login --name "$ACR_NAME"

  # Build locally (uses warm Docker layer cache)
  echo "  Building ${FULL_IMAGE}..."
  docker build \
    -t "$FULL_IMAGE" \
    -f "$DOCKERFILE" \
    "$BUILD_CONTEXT"

  # Push to ACR
  echo "  Pushing to ACR..."
  docker push "$FULL_IMAGE"
  echo "  ✓ ${FULL_IMAGE} pushed"

  # For worker, also tag as worker if building from API source
  if [[ "$COMPONENT" == "worker" ]]; then
    API_IMAGE="${ACR_LOGIN_SERVER}/ats-api:${IMAGE_TAG}"
    docker tag "$FULL_IMAGE" "$API_IMAGE"
  fi

else
  echo ""
  echo "[Step 2] Building via ACR Build..."

  if [[ "$COMPONENT" == "worker" ]]; then
    # Worker uses the same image as API — import instead of rebuilding
    echo "  Worker uses the API image. Checking if ats-api:${IMAGE_TAG} exists..."
    if az acr repository show --name "$ACR_NAME" --image "ats-api:${IMAGE_TAG}" &>/dev/null; then
      echo "  Importing ats-api:${IMAGE_TAG} as ${IMAGE_NAME}:${IMAGE_TAG}..."
      az acr import \
        --name "$ACR_NAME" \
        --source "${ACR_LOGIN_SERVER}/ats-api:${IMAGE_TAG}" \
        --image "${IMAGE_NAME}:${IMAGE_TAG}" \
        --force 2>/dev/null || true
      echo "  ✓ ${IMAGE_NAME}:${IMAGE_TAG} imported"
    else
      echo "  ats-api:${IMAGE_TAG} not found. Building from source..."
      az acr build \
        --registry "$ACR_NAME" \
        --image "${IMAGE_NAME}:${IMAGE_TAG}" \
        --file "$DOCKERFILE" \
        "$BUILD_CONTEXT" \
        --no-logs
      echo "  ✓ ${IMAGE_NAME}:${IMAGE_TAG} built and pushed"
    fi
  else
    echo "  Building ${IMAGE_NAME}:${IMAGE_TAG}..."
    az acr build \
      --registry "$ACR_NAME" \
      --image "${IMAGE_NAME}:${IMAGE_TAG}" \
      --file "$DOCKERFILE" \
      "$BUILD_CONTEXT" \
      --no-logs 2>&1 || {
        echo "  Build failed. Retrying..."
        az acr build \
          --registry "$ACR_NAME" \
          --image "${IMAGE_NAME}:${IMAGE_TAG}" \
          --file "$DOCKERFILE" \
          "$BUILD_CONTEXT" \
          --no-logs
      }
    echo "  ✓ ${IMAGE_NAME}:${IMAGE_TAG} built and pushed"
  fi
fi

###############################################################################
# Step 3: Update Container App
###############################################################################
echo ""
echo "[Step 3] Updating Container App '${APP_NAME}'..."

# Verify the Container App exists
if ! az containerapp show --name "$APP_NAME" --resource-group "$RESOURCE_GROUP" &>/dev/null; then
  echo "  Error: Container App '$APP_NAME' not found."
  echo "  Run a full deployment first: ./deploy.sh $ENV"
  exit 1
fi

az containerapp update \
  --name "$APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --image "$FULL_IMAGE" \
  -o none

echo "  ✓ $APP_NAME updated to ${IMAGE_NAME}:${IMAGE_TAG}"

###############################################################################
# Step 4: Health check
###############################################################################
echo ""
echo "[Step 4] Health check..."

if [[ -n "$HEALTH_PATH" ]]; then
  APP_FQDN=$(az containerapp show \
    --name "$APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query "properties.configuration.ingress.fqdn" -o tsv 2>/dev/null || echo "")

  if [[ -n "$APP_FQDN" ]]; then
    HEALTH_URL="https://${APP_FQDN}${HEALTH_PATH}"
    echo "  Checking $HEALTH_URL..."
    echo "  Waiting 15s for cold start..."
    sleep 15

    HEALTH_STATUS=$(curl -s -o /dev/null -w "%{http_code}" "$HEALTH_URL" \
      --connect-timeout 10 --max-time 30 2>/dev/null || echo "000")

    if [[ "$HEALTH_STATUS" == "200" ]]; then
      echo "  ✓ Health check: PASS (HTTP 200)"
    else
      echo "  ⚠ Health check: HTTP $HEALTH_STATUS (container may still be starting)"
      echo "  Try: curl $HEALTH_URL"
    fi
  else
    echo "  Skipping — no ingress FQDN found."
  fi
else
  echo "  Skipping — worker has no health endpoint."
fi

###############################################################################
# Summary
###############################################################################
END_TIME=$(date +%s)
DURATION=$((END_TIME - START_TIME))

echo ""
echo "============================================================"
echo "Deploy Image Complete — ${COMPONENT_UPPER} → ${ENV_UPPER}"
echo "============================================================"
echo "Image:     $FULL_IMAGE"
echo "App:       $APP_NAME"
echo "Duration:  ${DURATION}s"
echo "============================================================"
