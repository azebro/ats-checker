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

DEPLOY_OUTPUT=$(az deployment group create \
  --resource-group "$RESOURCE_GROUP" \
  --template-file "$TEMPLATE_FILE" \
  --parameters "$PARAM_FILE" \
  --name "${DEPLOYMENT_NAME}-infra" \
  -o none 2>&1) || {
    # Check if the only failure is container apps (expected on first deploy with no images)
    if echo "$DEPLOY_OUTPUT" | grep -q "ContainerAppOperationError"; then
      echo "  Infrastructure deployed. Container Apps failed (expected — images not yet in ACR)."
    else
      echo "$DEPLOY_OUTPUT"
      echo "  Deployment failed with unexpected error. Check Azure portal for details."
      echo "  Deployment name: ${DEPLOYMENT_NAME}-infra"
      exit 1
    fi
  }

echo "  Infrastructure: DEPLOYED"

###############################################################################
# Step 3: Build and deploy container images via deploy-image.sh
###############################################################################
DEPLOY_IMAGE_SCRIPT="$SCRIPT_DIR/deploy-image.sh"

if [[ "$SKIP_BUILD" == "true" ]]; then
  echo ""
  echo "[Step 3] Deploying existing images (--skip-build)..."
  "$DEPLOY_IMAGE_SCRIPT" "$ENV" api --skip-build
  "$DEPLOY_IMAGE_SCRIPT" "$ENV" worker --skip-build
else
  echo ""
  echo "[Step 3] Building and deploying container images..."
  if [[ "$FORCE_BUILD" == "true" ]]; then
    "$DEPLOY_IMAGE_SCRIPT" "$ENV" api --force-build
    "$DEPLOY_IMAGE_SCRIPT" "$ENV" worker --force-build
  else
    "$DEPLOY_IMAGE_SCRIPT" "$ENV" api
    "$DEPLOY_IMAGE_SCRIPT" "$ENV" worker
  fi
fi

###############################################################################
# Step 4: Get deployment outputs
###############################################################################
echo ""
echo "[Step 4] Deployment outputs..."

API_APP_NAME="${NAME_PREFIX:-ats}-api-${ENV}"
API_FQDN=$(az containerapp show \
  --name "$API_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --query "properties.configuration.ingress.fqdn" -o tsv 2>/dev/null || echo "")
if [[ -n "$API_FQDN" ]]; then
  API_URL="https://${API_FQDN}"
else
  API_URL="unavailable"
fi

echo "  API URL: $API_URL"

###############################################################################
# Summary
###############################################################################
echo ""
echo "============================================================"
echo "Deployment Complete — ${ENV_UPPER}"
echo "============================================================"
echo "Resource Group:    $RESOURCE_GROUP"
echo "API URL:           $API_URL"
echo ""
echo "Next steps:"
echo "  - Deploy an AI model: see deployment guide Step 6"
echo "  - Test: curl ${API_URL}/api/v1/cv/validate -F 'file=@cv.pdf'"
echo "============================================================"
