targetScope = 'resourceGroup'

@description('Deployment environment.')
@allowed([
  'dev'
  'test'
  'prod'
])
param environment string

@description('Azure region for all resources.')
param location string = resourceGroup().location

@description('Resource name prefix.')
param namePrefix string = 'ats'

@description('Optional extra tags merged with the default project/environment tags.')
param tags object = {}

@description('Container registry SKU. Premium is required for private endpoints and retention policies.')
@allowed([
  'Basic'
  'Standard'
  'Premium'
])
param containerRegistrySku string = 'Basic'

@description('Azure SQL database performance tier.')
@allowed([
  'S0'
  'S1'
  'S2'
])
param sqlDatabaseSku string = 'S0'

@description('Storage account replication mode.')
@allowed([
  'LRS'
  'GRS'
])
param storageSku string = 'LRS'

@description('Azure AI Search SKU. Private endpoints are only available on Basic or higher.')
@allowed([
  'free'
  'basic'
  'standard'
])
param aiSearchSku string = 'free'

@description('Azure Service Bus SKU. Private endpoints require Premium, so Basic/Standard remain public with RBAC and queue controls.')
@allowed([
  'Basic'
  'Standard'
  'Premium'
])
param serviceBusSku string = 'Basic'

@description('GPU compute mode: shared ACI for lower environments, VM placeholder for prod.')
@allowed([
  'aci-shared'
  'vm-dedicated'
])
param gpuMode string = 'aci-shared'

@description('API container CPU allocation expressed as a decimal string.')
param apiCpu string = '0.25'

@description('API container memory allocation.')
param apiMemory string = '0.5Gi'

@description('Worker container CPU allocation expressed as a decimal string.')
param workerCpu string = '0.5'

@description('Worker container memory allocation.')
param workerMemory string = '1Gi'

@description('Minimum API replica count.')
param apiMinReplicas int = 1

@description('Maximum API replica count.')
param apiMaxReplicas int = 2

@description('Minimum worker replica count.')
param workerMinReplicas int = 0

@description('Maximum worker replica count.')
param workerMaxReplicas int = 3

@description('Blob container used for uploaded CVs and JDs.')
param blobContainerName string = 'uploads'

@description('Primary Service Bus queue used for async validation jobs.')
param serviceBusQueueName string = 'cv-validation-jobs'

@description('Deploy private endpoints where the chosen SKU supports them.')
param enablePrivateEndpoints bool = true

@description('Deploy the GPU ACI placeholder for OCR workloads. Disable in dev/test to save costs.')
param enableGpuCompute bool = false

@description('OpenAI model name to deploy in AI Foundry (e.g. gpt-4o, gpt-5.3-chat).')
param aiModelName string = 'gpt-4o'

@description('Model version. Leave empty for the latest default.')
param aiModelVersion string = ''

@description('Logical deployment name the app uses to call the model.')
param aiDeploymentName string = 'gpt-4o'

@description('Provisioned throughput capacity (thousands of tokens per minute).')
param aiModelCapacity int = 10

@description('Private RFC1918 address space for the project VNet.')
param vnetAddressSpace string = '10.42.0.0/16'

@description('Container Apps infrastructure subnet prefix (/23 or larger recommended).')
param containerAppsSubnetPrefix string = '10.42.0.0/23'

@description('GPU subnet prefix.')
param gpuSubnetPrefix string = '10.42.2.0/24'

@description('Data subnet prefix for SQL, Search and Storage integrations.')
param dataSubnetPrefix string = '10.42.3.0/24'

@description('Dedicated subnet for Azure Private Endpoints.')
param privateEndpointSubnetPrefix string = '10.42.4.0/24'

@description('Default image tag for both the API and worker containers.')
param imageTag string = 'latest'

param apiImageRepository string = 'ats-api'
param workerImageRepository string = 'ats-worker'

@description('Source code archive URL for ACR build (e.g. GitHub tarball). Leave empty to skip image builds — images must already exist in ACR.')
param sourceUrl string = ''

@description('Force image rebuild even if the tag already exists. Pass utcNow() to always rebuild.')
param forceRebuildToken string = ''

var commonTags = union(tags, {
  project: 'ats-checker'
  environment: environment
})

module networking './modules/networking.bicep' = {
  name: 'networking-${environment}'
  params: {
    environment: environment
    location: location
    namePrefix: namePrefix
    tags: commonTags
    vnetAddressSpace: vnetAddressSpace
    containerAppsSubnetPrefix: containerAppsSubnetPrefix
    gpuSubnetPrefix: gpuSubnetPrefix
    dataSubnetPrefix: dataSubnetPrefix
    privateEndpointSubnetPrefix: privateEndpointSubnetPrefix
    gpuMode: gpuMode
  }
}

module managedIdentity './modules/managed-identity.bicep' = {
  name: 'managed-identity-${environment}'
  params: {
    environment: environment
    location: location
    namePrefix: namePrefix
    tags: commonTags
  }
}

module keyVault './modules/key-vault.bicep' = {
  name: 'key-vault-${environment}'
  params: {
    environment: environment
    location: location
    namePrefix: namePrefix
    tags: commonTags
    privateEndpointSubnetId: networking.outputs.privateEndpointSubnetId
    privateDnsZoneId: networking.outputs.privateDnsZoneIds.keyVault
    enablePrivateEndpoint: enablePrivateEndpoints
    logAnalyticsWorkspaceId: logAnalytics.outputs.workspaceId
    enableLock: environment == 'prod'
  }
}

module logAnalytics './modules/log-analytics.bicep' = {
  name: 'log-analytics-${environment}'
  params: {
    environment: environment
    location: location
    namePrefix: namePrefix
    tags: commonTags
  }
}

module appInsights './modules/app-insights.bicep' = {
  name: 'app-insights-${environment}'
  params: {
    environment: environment
    location: location
    namePrefix: namePrefix
    tags: commonTags
    logAnalyticsWorkspaceId: logAnalytics.outputs.workspaceId
  }
}

module containerRegistry './modules/container-registry.bicep' = {
  name: 'container-registry-${environment}'
  params: {
    environment: environment
    location: location
    namePrefix: namePrefix
    tags: commonTags
    sku: containerRegistrySku
    privateEndpointSubnetId: networking.outputs.privateEndpointSubnetId
    privateDnsZoneId: networking.outputs.privateDnsZoneIds.acr
    enablePrivateEndpoint: enablePrivateEndpoints
  }
}

module sqlDatabase './modules/sql-database.bicep' = {
  name: 'sql-database-${environment}'
  params: {
    environment: environment
    location: location
    namePrefix: namePrefix
    tags: commonTags
    sqlEntraAdminObjectId: managedIdentity.outputs.principalId
    sqlEntraAdminName: managedIdentity.outputs.name
    databaseSku: sqlDatabaseSku
    privateEndpointSubnetId: networking.outputs.privateEndpointSubnetId
    privateDnsZoneId: networking.outputs.privateDnsZoneIds.sql
    enablePrivateEndpoint: enablePrivateEndpoints
    logAnalyticsWorkspaceId: logAnalytics.outputs.workspaceId
    enableLock: environment == 'prod'
  }
}

module storageAccount './modules/storage-account.bicep' = {
  name: 'storage-account-${environment}'
  params: {
    environment: environment
    location: location
    namePrefix: namePrefix
    tags: commonTags
    sku: storageSku
    blobContainerName: blobContainerName
    privateEndpointSubnetId: networking.outputs.privateEndpointSubnetId
    privateDnsZoneId: networking.outputs.privateDnsZoneIds.blob
    enablePrivateEndpoint: enablePrivateEndpoints
    logAnalyticsWorkspaceId: logAnalytics.outputs.workspaceId
    enableLock: environment == 'prod'
  }
}

module aiSearch './modules/ai-search.bicep' = {
  name: 'ai-search-${environment}'
  params: {
    environment: environment
    location: location
    namePrefix: namePrefix
    tags: commonTags
    sku: aiSearchSku
    privateEndpointSubnetId: networking.outputs.privateEndpointSubnetId
    privateDnsZoneId: networking.outputs.privateDnsZoneIds.search
    enablePrivateEndpoint: enablePrivateEndpoints
  }
}

module aiFoundry './modules/ai-foundry.bicep' = {
  name: 'ai-foundry-${environment}'
  params: {
    environment: environment
    location: location
    namePrefix: namePrefix
    tags: commonTags
    privateEndpointSubnetId: networking.outputs.privateEndpointSubnetId
    privateDnsZoneId: networking.outputs.privateDnsZoneIds.aiFoundry
    enablePrivateEndpoint: enablePrivateEndpoints
  }
}

module aiModelDeployment './modules/ai-model-deployment.bicep' = {
  name: 'ai-model-deployment-${environment}'
  params: {
    accountName: aiFoundry.outputs.name
    modelName: aiModelName
    modelVersion: aiModelVersion
    deploymentName: aiDeploymentName
    modelCapacity: aiModelCapacity
  }
}

module serviceBus './modules/service-bus.bicep' = {
  name: 'service-bus-${environment}'
  params: {
    environment: environment
    location: location
    namePrefix: namePrefix
    tags: commonTags
    sku: serviceBusSku
    queueName: serviceBusQueueName
    privateEndpointSubnetId: networking.outputs.privateEndpointSubnetId
    privateDnsZoneId: networking.outputs.privateDnsZoneIds.serviceBus
    enablePrivateEndpoint: enablePrivateEndpoints
  }
}

module gpuCompute './modules/gpu-compute.bicep' = if (enableGpuCompute) {
  name: 'gpu-compute-${environment}'
  params: {
    environment: environment
    location: location
    namePrefix: namePrefix
    tags: commonTags
    gpuMode: gpuMode
    subnetId: networking.outputs.gpuSubnetId
    userAssignedIdentityId: managedIdentity.outputs.resourceId
  }
}

module acrBuildApi './modules/acr-build.bicep' = {
  name: 'acr-build-api-${environment}'
  params: {
    location: location
    acrName: containerRegistry.outputs.name
    imageRepository: apiImageRepository
    imageTag: imageTag
    sourceUrl: sourceUrl
    forceRebuildToken: forceRebuildToken
  }
}

module acrBuildWorker './modules/acr-build.bicep' = {
  name: 'acr-build-worker-${environment}'
  dependsOn: [
    acrBuildApi
  ]
  params: {
    location: location
    acrName: containerRegistry.outputs.name
    imageRepository: workerImageRepository
    imageTag: imageTag
    sourceUrl: sourceUrl
    forceRebuildToken: forceRebuildToken
  }
}

module containerApps './modules/container-apps.bicep' = {
  name: 'container-apps-${environment}'
  dependsOn: [
    acrBuildApi
    acrBuildWorker
  ]
  params: {
    environment: environment
    location: location
    namePrefix: namePrefix
    tags: commonTags
    containerAppsSubnetId: networking.outputs.containerAppsSubnetId
    logAnalyticsWorkspaceId: logAnalytics.outputs.workspaceId
    appInsightsConnectionString: appInsights.outputs.connectionString
    acrName: containerRegistry.outputs.name
    acrLoginServer: containerRegistry.outputs.loginServer
    sqlServerName: sqlDatabase.outputs.serverName
    sqlServerFqdn: sqlDatabase.outputs.fullyQualifiedDomainName
    sqlDatabaseName: sqlDatabase.outputs.databaseName
    storageAccountName: storageAccount.outputs.accountName
    blobContainerName: storageAccount.outputs.blobContainerName
    keyVaultName: keyVault.outputs.name
    keyVaultUri: keyVault.outputs.vaultUri
    aiSearchName: aiSearch.outputs.name
    aiSearchEndpoint: aiSearch.outputs.endpoint
    aiFoundryName: aiFoundry.outputs.name
    aiFoundryEndpoint: aiFoundry.outputs.endpoint
    aiFoundryDeploymentName: aiModelDeployment.outputs.deploymentName
    serviceBusNamespaceName: serviceBus.outputs.namespaceName
    serviceBusQueueName: serviceBus.outputs.queueName
    bootstrapIdentityResourceId: managedIdentity.outputs.resourceId
    bootstrapIdentityClientId: managedIdentity.outputs.clientId
    bootstrapIdentityPrincipalId: managedIdentity.outputs.principalId
    apiCpu: apiCpu
    apiMemory: apiMemory
    workerCpu: workerCpu
    workerMemory: workerMemory
    apiMinReplicas: apiMinReplicas
    apiMaxReplicas: apiMaxReplicas
    workerMinReplicas: workerMinReplicas
    workerMaxReplicas: workerMaxReplicas
    apiImageRepository: apiImageRepository
    workerImageRepository: workerImageRepository
    imageTag: imageTag
  }
}

module frontendApp './modules/frontend-app.bicep' = {
  name: 'frontend-app-${environment}'
  dependsOn: [
    acrBuildApi
  ]
  params: {
    environment: environment
    location: location
    namePrefix: namePrefix
    tags: commonTags
    managedEnvironmentId: containerApps.outputs.environmentId
    acrLoginServer: containerRegistry.outputs.loginServer
    bootstrapIdentityResourceId: managedIdentity.outputs.resourceId
    apiUrl: containerApps.outputs.apiUrl
    imageTag: imageTag
  }
}

output resourceIds object = {
  network: networking.outputs.vnetId
  managedIdentity: managedIdentity.outputs.resourceId
  keyVault: keyVault.outputs.resourceId
  logAnalytics: logAnalytics.outputs.workspaceId
  appInsights: appInsights.outputs.resourceId
  containerRegistry: containerRegistry.outputs.resourceId
  sqlServer: sqlDatabase.outputs.serverResourceId
  sqlDatabase: sqlDatabase.outputs.databaseResourceId
  storage: storageAccount.outputs.resourceId
  aiSearch: aiSearch.outputs.resourceId
  aiFoundry: aiFoundry.outputs.resourceId
  serviceBus: serviceBus.outputs.resourceId
  gpuCompute: enableGpuCompute ? gpuCompute!.outputs.gpuComputeId : 'disabled'
  containerAppsEnvironment: containerApps.outputs.environmentId
  apiApp: containerApps.outputs.apiAppId
  workerApp: containerApps.outputs.workerAppId
  frontendApp: frontendApp.outputs.frontendAppId
}

output connectionDetails object = {
  apiUrl: containerApps.outputs.apiUrl
  sqlServerFqdn: sqlDatabase.outputs.fullyQualifiedDomainName
  sqlDatabaseName: sqlDatabase.outputs.databaseName
  storageAccount: storageAccount.outputs.accountName
  blobContainer: storageAccount.outputs.blobContainerName
  searchEndpoint: aiSearch.outputs.endpoint
  aiFoundryEndpoint: aiFoundry.outputs.endpoint
  keyVaultUri: keyVault.outputs.vaultUri
  serviceBusNamespace: serviceBus.outputs.fullyQualifiedNamespace
  serviceBusQueue: serviceBus.outputs.queueName
  gpuEndpoint: enableGpuCompute ? gpuCompute!.outputs.endpoint : 'disabled'
  frontendUrl: frontendApp.outputs.frontendUrl
}

