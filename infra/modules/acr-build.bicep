@allowed([
  'dev'
  'test'
  'prod'
])
param environment string

param location string
param tags object = {}

@description('ACR resource name.')
param acrName string

@description('Repository name for the image (e.g. ats-api).')
param imageRepository string

@description('Image tag to build.')
param imageTag string = 'latest'

@description('Relative path to the Dockerfile inside the source context.')
param dockerfilePath string = 'backend/Dockerfile'

@description('Build context directory relative to the repository root.')
param contextPath string = 'backend'

@description('Source code archive URL (e.g. GitHub tarball). When empty, build is skipped and the image is assumed to already exist.')
param sourceUrl string = ''

@description('Resource ID of the user-assigned managed identity used to run the build script.')
param identityResourceId string

@description('Force rebuild even if the image already exists. Pass utcNow() to always rebuild.')
param forceRebuildToken string = ''

var fullImageName = '${imageRepository}:${imageTag}'

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: acrName
}

// Grant the build identity AcrPush so it can push built images
var acrPushRoleId = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions',
  '8311e382-0749-4cb8-b61a-304f252e45ec'
)

resource buildIdentityAcrPush 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, identityResourceId, 'acr-push')
  scope: acr
  properties: {
    roleDefinitionId: acrPushRoleId
    principalId: reference(identityResourceId, '2023-01-31').principalId
    principalType: 'ServicePrincipal'
  }
}

resource buildScript 'Microsoft.Resources/deploymentScripts@2023-08-01' = if (sourceUrl != '') {
  name: 'acr-build-${imageRepository}-${environment}'
  location: location
  tags: tags
  kind: 'AzureCLI'
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${identityResourceId}': {}
    }
  }
  dependsOn: [
    buildIdentityAcrPush
  ]
  properties: {
    azCliVersion: '2.63.0'
    retentionInterval: 'PT1H'
    timeout: 'PT20M'
    forceUpdateTag: forceRebuildToken
    scriptContent: '''
      set -euo pipefail

      echo "Checking if image ${IMAGE} already exists in ACR ${ACR_NAME}..."
      EXISTS=$(az acr manifest list-metadata \
        --registry "$ACR_NAME" \
        --name "$REPOSITORY" \
        --query "length([?tags[?contains(@, '${TAG}')]])" \
        -o tsv 2>/dev/null || echo "0")

      if [ "$EXISTS" != "0" ] && [ "$FORCE_REBUILD" != "true" ]; then
        echo "Image ${IMAGE} already exists. Skipping build."
        echo "{\"built\": false, \"image\": \"${IMAGE}\", \"skipped\": true}" > $AZ_SCRIPTS_OUTPUT_PATH
        exit 0
      fi

      echo "Building ${IMAGE} from source ${SOURCE_URL}..."
      az acr build \
        --registry "$ACR_NAME" \
        --image "$IMAGE" \
        --file "${CONTEXT_PATH}/${DOCKERFILE_PATH}" \
        "$SOURCE_URL"

      echo "{\"built\": true, \"image\": \"${IMAGE}\"}" > $AZ_SCRIPTS_OUTPUT_PATH
    '''
    environmentVariables: [
      { name: 'ACR_NAME', value: acrName }
      { name: 'REPOSITORY', value: imageRepository }
      { name: 'TAG', value: imageTag }
      { name: 'IMAGE', value: fullImageName }
      { name: 'DOCKERFILE_PATH', value: dockerfilePath }
      { name: 'CONTEXT_PATH', value: contextPath }
      { name: 'SOURCE_URL', value: sourceUrl }
      { name: 'FORCE_REBUILD', value: forceRebuildToken != '' ? 'true' : 'false' }
    ]
  }
}

output image string = '${acr.properties.loginServer}/${fullImageName}'
