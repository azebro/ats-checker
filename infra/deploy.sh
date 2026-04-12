#!/usr/bin/env bash
# deploy.sh — End-to-end deployment for ATS CV Validator
#
# Usage:
#   ./deploy.sh dev                    # Deploy dev environment
#   ./deploy.sh dev --skip-build       # Deploy without rebuilding images
#   ./deploy.sh dev --force-build      # Force rebuild even if images exist
#   ./deploy.sh test                   # Deploy test environment
#   ./deploy.sh prod                   # Deploy prod environment
#
# Prerequisites:
#   - Azure CLI logged in (az login)
#   - Correct subscription set (az account set --subscription <id>)
#   - Resource group must exist (created separately for safety)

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
INFRA_DIR="$PROJECT_ROOT/infra"
BACKEND_DIR="$PROJECT_ROOT/backend"

RESOURCE_GROUP="rg-ats-checker-${ENV}"
PARAM_FILE="$INFRA_DIR/parameters/${ENV}.bicepparam"
TEMPLATE_FILE="$INFRA_DIR/main.bicep"
DEPLOYMENT_NAME="ats-deploy-${ENV}-$(date +%Y%m%d%H%M%S)"

API_IMAGE="ats-api"
WORKER_IMAGE="ats-worker"
IMAGE_TAG="latest"

ENV_UPPER=$(echo "$ENV" | tr '[:lower:]' '[:upper:]')

echo "============================================================"
echo "ATS CV Validator — ${ENV_UPPER} Deployment"
echo "============================================================"
echo "Resource Group:  $RESOURCE_GROUP"
echo "Template:        $TEMPLATE_FILE"
echo "Parameters:      $PARAM_FILE"
echo "Deployment Name: $DEPLOYMENT_NAME"
echo "Skip Build:      $SKIP_BUILD"
echo "Force Build:     $FORCE_BUILD"
echo "------------------------------------------------------------"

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
SUBSCRIPTION_ID=$(az account show --query id -o tsv)
echo "  Subscription: $SUBSCRIPTION ($SUBSCRIPTION_ID)"

if ! az group show --name "$RESOURCE_GROUP" &>/dev/null; then
  echo "Error: Resource group '$RESOURCE_GROUP' does not exist."
  echo "Create it first: az group create --name $RESOURCE_GROUP --location uksouth --tags project=ats-checker environment=$ENV"
  exit 1
fi
echo "  Resource Group: $RESOURCE_GROUP (exists)"

if [[ ! -f "$PARAM_FILE" ]]; then
  echo "Error: Parameter file not found: $PARAM_FILE"
  exit 1
fi
echo "  Parameter file: OK"
echo "  Prerequisites: PASS"

###############################################################################
# Step 1: Validate Bicep template
###############################################################################
echo ""
echo "[Step 1] Validating Bicep template..."
az deployment group validate \
  --resource-group "$RESOURCE_GROUP" \
  --template-file "$TEMPLATE_FILE" \
  --parameters "$PARAM_FILE" \
  -o none
echo "  Validation: PASS"

###############################################################################
# Step 2: Deploy infrastructure (without container images)
#         This creates all Azure resources. Container Apps will fail to start
#         if images don't exist yet — that's expected on first deploy.
###############################################################################
echo ""
echo "[Step 2] Deploying infrastructure..."
echo "  This may take 10-15 minutes..."

az deployment group create \
  --resource-group "$RESOURCE_GROUP" \
  --template-file "$TEMPLATE_FILE" \
  --parameters "$PARAM_FILE" \
  --name "${DEPLOYMENT_NAME}-infra" \
  -o none 2>&1 || {
    # Check if the only failure is container apps (expected on first deploy with no images)
    ERROR_OUTPUT=$(az deployment group show \
      --resource-group "$RESOURCE_GROUP" \
      --name "${DEPLOYMENT_NAME}-infra" \
      --query "properties.error.details[].code" \
      -o tsv 2>/dev/null || echo "unknown")

    if echo "$ERROR_OUTPUT" | grep -q "ContainerAppOperationError"; then
      echo "  Infrastructure deployed. Container Apps failed (expected — images not yet in ACR)."
    else
      echo "  Deployment failed with unexpected error. Check Azure portal for details."
      echo "  Deployment name: ${DEPLOYMENT_NAME}-infra"
      exit 1
    fi
  }

echo "  Infrastructure: DEPLOYED"

###############################################################################
# Step 3: Get ACR details from deployed resources
###############################################################################
echo ""
echo "[Step 3] Discovering ACR details..."

ACR_NAME=$(az acr list --resource-group "$RESOURCE_GROUP" --query "[0].name" -o tsv)
if [[ -z "$ACR_NAME" ]]; then
  echo "Error: No ACR found in resource group $RESOURCE_GROUP"
  exit 1
fi

ACR_LOGIN_SERVER=$(az acr show --name "$ACR_NAME" --query loginServer -o tsv)
echo "  ACR Name:         $ACR_NAME"
echo "  ACR Login Server: $ACR_LOGIN_SERVER"

###############################################################################
# Step 4: Build and push container images
###############################################################################
if [[ "$SKIP_BUILD" == "true" ]]; then
  echo ""
  echo "[Step 4] Skipping image build (--skip-build)"

  # Verify images exist
  REPOS=$(az acr repository list --name "$ACR_NAME" -o tsv 2>/dev/null || echo "")
  if ! echo "$REPOS" | grep -q "$API_IMAGE"; then
    echo "  Warning: $API_IMAGE image not found in ACR. Deployment may fail."
  fi
  if ! echo "$REPOS" | grep -q "$WORKER_IMAGE"; then
    echo "  Warning: $WORKER_IMAGE image not found in ACR. Deployment may fail."
  fi
else
  echo ""
  echo "[Step 4] Building and pushing container images via ACR Build..."

  # Check if images already exist and skip unless forced
  if [[ "$FORCE_BUILD" != "true" ]]; then
    EXISTING_REPOS=$(az acr repository list --name "$ACR_NAME" -o tsv 2>/dev/null || echo "")
    if echo "$EXISTING_REPOS" | grep -q "$API_IMAGE"; then
      echo "  $API_IMAGE:$IMAGE_TAG already exists. Use --force-build to rebuild."
      SKIP_API_BUILD=true
    else
      SKIP_API_BUILD=false
    fi
  else
    SKIP_API_BUILD=false
  fi

  if [[ "$SKIP_API_BUILD" == "false" ]]; then
    echo "  Building $API_IMAGE:$IMAGE_TAG (this takes 5-10 minutes)..."
    az acr build \
      --registry "$ACR_NAME" \
      --image "${API_IMAGE}:${IMAGE_TAG}" \
      --file "$BACKEND_DIR/Dockerfile" \
      "$BACKEND_DIR" \
      --no-logs 2>&1 || {
        # Retry once — ACR build agents can be flaky
        echo "  Build failed. Retrying..."
        az acr build \
          --registry "$ACR_NAME" \
          --image "${API_IMAGE}:${IMAGE_TAG}" \
          --file "$BACKEND_DIR/Dockerfile" \
          "$BACKEND_DIR" \
          --no-logs
      }
    echo "  $API_IMAGE:$IMAGE_TAG — PUSHED"
  fi

  # Import API image as worker (instant copy, no rebuild needed)
  echo "  Importing $API_IMAGE:$IMAGE_TAG as $WORKER_IMAGE:$IMAGE_TAG..."
  az acr import \
    --name "$ACR_NAME" \
    --source "${ACR_LOGIN_SERVER}/${API_IMAGE}:${IMAGE_TAG}" \
    --image "${WORKER_IMAGE}:${IMAGE_TAG}" \
    --force 2>/dev/null || true
  echo "  $WORKER_IMAGE:$IMAGE_TAG — IMPORTED"
fi

# Verify both images exist
echo ""
echo "  Verifying images in ACR..."
FINAL_REPOS=$(az acr repository list --name "$ACR_NAME" -o tsv 2>/dev/null || echo "")
for IMG in "$API_IMAGE" "$WORKER_IMAGE"; do
  if echo "$FINAL_REPOS" | grep -q "$IMG"; then
    echo "  ✓ $IMG"
  else
    echo "  ✗ $IMG — MISSING"
    echo "Error: Required image $IMG not found in ACR."
    exit 1
  fi
done

###############################################################################
# Step 5: Re-deploy to update Container Apps with images
###############################################################################
echo ""
echo "[Step 5] Updating Container Apps with deployed images..."

az deployment group create \
  --resource-group "$RESOURCE_GROUP" \
  --template-file "$TEMPLATE_FILE" \
  --parameters "$PARAM_FILE" \
  --name "${DEPLOYMENT_NAME}-apps" \
  -o none

echo "  Container Apps: DEPLOYED"

###############################################################################
# Step 6: Get deployment outputs
###############################################################################
echo ""
echo "[Step 6] Deployment outputs..."

API_URL=$(az deployment group show \
  --resource-group "$RESOURCE_GROUP" \
  --name "${DEPLOYMENT_NAME}-apps" \
  --query "properties.outputs.connectionDetails.value.apiUrl" \
  -o tsv 2>/dev/null || echo "unavailable")

echo "  API URL: $API_URL"

###############################################################################
# Step 7: Health check
###############################################################################
echo ""
echo "[Step 7] Running health checks..."

if [[ "$API_URL" != "unavailable" && -n "$API_URL" ]]; then
  # Wait for Container Apps to start (can take 1-2 minutes for cold start)
  echo "  Waiting 30s for Container Apps cold start..."
  sleep 30

  HEALTH_STATUS=$(curl -s -o /dev/null -w "%{http_code}" "${API_URL}/api/v1/health" --connect-timeout 10 --max-time 30 2>/dev/null || echo "000")

  if [[ "$HEALTH_STATUS" == "200" ]]; then
    echo "  Health check: PASS (HTTP 200)"
    HEALTH_RESPONSE=$(curl -s "${API_URL}/api/v1/health" --max-time 10 2>/dev/null || echo "{}")
    echo "  Response: $HEALTH_RESPONSE"
  else
    echo "  Health check: HTTP $HEALTH_STATUS (container may still be starting)"
    echo "  Try manually: curl ${API_URL}/api/v1/health"
  fi
else
  echo "  Skipping health check — API URL not available from deployment outputs."
  echo "  Check Container Apps status in the Azure portal."
fi

###############################################################################
# Summary
###############################################################################
echo ""
echo "============================================================"
echo "Deployment Complete — ${ENV_UPPER}"
echo "============================================================"
echo "Resource Group:    $RESOURCE_GROUP"
echo "ACR:               $ACR_LOGIN_SERVER"
echo "API Image:         ${ACR_LOGIN_SERVER}/${API_IMAGE}:${IMAGE_TAG}"
echo "Worker Image:      ${ACR_LOGIN_SERVER}/${WORKER_IMAGE}:${IMAGE_TAG}"
echo "API URL:           $API_URL"
echo ""
echo "Next steps:"
echo "  - Deploy an AI model: see deployment guide Step 6"
echo "  - Test: curl ${API_URL}/api/v1/cv/validate -F 'file=@cv.pdf'"
echo "============================================================"
