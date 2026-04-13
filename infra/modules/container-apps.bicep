@allowed([
  'dev'
  'test'
  'prod'
])
param environment string

param location string
param namePrefix string = 'ats'
param tags object = {}

param containerAppsSubnetId string
param logAnalyticsWorkspaceId string
param logAnalyticsCustomerId string
@secure()
param logAnalyticsSharedKey string
param appInsightsConnectionString string
param acrName string
param acrLoginServer string
param sqlServerName string
param sqlServerFqdn string
param sqlDatabaseName string
param storageAccountName string
param blobContainerName string
param keyVaultName string
param keyVaultUri string
param aiSearchName string
param aiSearchEndpoint string
param aiFoundryName string
param aiFoundryEndpoint string

@description('Logical model deployment name within AI Foundry.')
param aiFoundryDeploymentName string

param serviceBusNamespaceName string
param serviceBusQueueName string
param bootstrapIdentityResourceId string
param bootstrapIdentityClientId string
param bootstrapIdentityPrincipalId string
param apiCpu string = '0.25'
param apiMemory string = '0.5Gi'
param workerCpu string = '0.5'
param workerMemory string = '1Gi'
param apiMinReplicas int = 1
param apiMaxReplicas int = 2
param workerMinReplicas int = 0
param workerMaxReplicas int = 3
param apiImageRepository string = 'ats-api'
param workerImageRepository string = 'ats-worker'
param imageTag string = 'latest'

var commonTags = union(tags, {
  project: 'ats-checker'
  environment: environment
})
var managedEnvironmentName = '${namePrefix}-cae-${environment}'
var apiAppName = '${namePrefix}-api-${environment}'
var workerAppName = '${namePrefix}-worker-${environment}'
var acrPullRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')
var blobContributorRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'ba92f5b4-2d11-453d-a403-e96b0029c9fe')
var keyVaultSecretsUserRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'b86a8fe4-44ce-4948-aee5-eccb2c155cd7')
var serviceBusSenderRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39')
var serviceBusReceiverRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4f6d3b9b-027b-4f4c-9142-0e5a2a2247e0')
var cognitiveServicesUserRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'a97b65f3-24c7-4388-baec-2e87135dc908')
var searchDataContributorRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '8ebe5a00-799e-43f5-93ac-243d3dce84a7')

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: acrName
}

resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' existing = {
  name: storageAccountName
}

resource serviceBus 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: serviceBusNamespaceName
}

resource aiFoundry 'Microsoft.CognitiveServices/accounts@2023-05-01' existing = {
  name: aiFoundryName
}

resource aiSearch 'Microsoft.Search/searchServices@2023-11-01' existing = {
  name: aiSearchName
}

resource managedEnvironment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: managedEnvironmentName
  location: location
  tags: commonTags
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logAnalyticsCustomerId
        sharedKey: logAnalyticsSharedKey
      }
    }
    vnetConfiguration: {
      infrastructureSubnetId: containerAppsSubnetId
      internal: false
    }
  }
}

resource envDiagnostics 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  name: 'diag-${managedEnvironmentName}'
  scope: managedEnvironment
  properties: {
    workspaceId: logAnalyticsWorkspaceId
    logs: [
      {
        categoryGroup: 'allLogs'
        enabled: true
      }
    ]
  }
}

resource apiApp 'Microsoft.App/containerApps@2024-10-02-preview' = {
  name: apiAppName
  location: location
  tags: commonTags
  identity: {
    type: 'SystemAssigned, UserAssigned'
    userAssignedIdentities: {
      '${bootstrapIdentityResourceId}': {}
    }
  }
  properties: {
    managedEnvironmentId: managedEnvironment.id
    configuration: {
      activeRevisionsMode: 'Single'
      registries: [
        {
          server: acrLoginServer
          identity: bootstrapIdentityResourceId
        }
      ]
      ingress: {
        external: true
        targetPort: 8000
        transport: 'Auto'
        allowInsecure: false
      }
    }
    template: {
      containers: [
        {
          name: 'api'
          image: '${acrLoginServer}/${apiImageRepository}:${imageTag}'
          resources: {
            cpu: json(apiCpu)
            memory: apiMemory
          }
          env: [
            {
              name: 'ENVIRONMENT'
              value: environment
            }
            {
              name: 'APP_INSIGHTS_CONNECTION_STRING'
              value: appInsightsConnectionString
            }
            {
              name: 'KEY_VAULT_URL'
              value: keyVaultUri
            }
            {
              name: 'SQL_SERVER_NAME'
              value: sqlServerName
            }
            {
              name: 'SQL_SERVER_FQDN'
              value: sqlServerFqdn
            }
            {
              name: 'SQL_DATABASE_NAME'
              value: sqlDatabaseName
            }
            {
              name: 'STORAGE_ACCOUNT_NAME'
              value: storageAccountName
            }
            {
              name: 'BLOB_CONTAINER_NAME'
              value: blobContainerName
            }
            {
              name: 'SERVICE_BUS_NAMESPACE'
              value: serviceBusNamespaceName
            }
            {
              name: 'SERVICE_BUS_QUEUE'
              value: serviceBusQueueName
            }
            {
              name: 'AZURE_OPENAI_ENDPOINT'
              value: aiFoundryEndpoint
            }
            {
              name: 'AZURE_OPENAI_DEPLOYMENT'
              value: aiFoundryDeploymentName
            }
            {
              name: 'AI_SEARCH_ENDPOINT'
              value: aiSearchEndpoint
            }
            {
              name: 'BOOTSTRAP_IDENTITY_CLIENT_ID'
              value: bootstrapIdentityClientId
            }
          ]
        }
      ]
      scale: {
        minReplicas: apiMinReplicas
        maxReplicas: apiMaxReplicas
      }
    }
  }
}

resource workerApp 'Microsoft.App/containerApps@2024-10-02-preview' = {
  name: workerAppName
  location: location
  tags: commonTags
  identity: {
    type: 'SystemAssigned, UserAssigned'
    userAssignedIdentities: {
      '${bootstrapIdentityResourceId}': {}
    }
  }
  properties: {
    managedEnvironmentId: managedEnvironment.id
    configuration: {
      activeRevisionsMode: 'Single'
      registries: [
        {
          server: acrLoginServer
          identity: bootstrapIdentityResourceId
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'worker'
          image: '${acrLoginServer}/${workerImageRepository}:${imageTag}'
          resources: {
            cpu: json(workerCpu)
            memory: workerMemory
          }
          env: [
            {
              name: 'ENVIRONMENT'
              value: environment
            }
            {
              name: 'WORKER_MODE'
              value: 'true'
            }
            {
              name: 'APP_INSIGHTS_CONNECTION_STRING'
              value: appInsightsConnectionString
            }
            {
              name: 'KEY_VAULT_URL'
              value: keyVaultUri
            }
            {
              name: 'SQL_SERVER_NAME'
              value: sqlServerName
            }
            {
              name: 'SQL_SERVER_FQDN'
              value: sqlServerFqdn
            }
            {
              name: 'SQL_DATABASE_NAME'
              value: sqlDatabaseName
            }
            {
              name: 'STORAGE_ACCOUNT_NAME'
              value: storageAccountName
            }
            {
              name: 'BLOB_CONTAINER_NAME'
              value: blobContainerName
            }
            {
              name: 'SERVICE_BUS_NAMESPACE'
              value: serviceBusNamespaceName
            }
            {
              name: 'SERVICE_BUS_QUEUE'
              value: serviceBusQueueName
            }
            {
              name: 'AZURE_OPENAI_ENDPOINT'
              value: aiFoundryEndpoint
            }
            {
              name: 'AZURE_OPENAI_DEPLOYMENT'
              value: aiFoundryDeploymentName
            }
            {
              name: 'AI_SEARCH_ENDPOINT'
              value: aiSearchEndpoint
            }
            {
              name: 'BOOTSTRAP_IDENTITY_CLIENT_ID'
              value: bootstrapIdentityClientId
            }
          ]
        }
      ]
      scale: {
        minReplicas: workerMinReplicas
        maxReplicas: workerMaxReplicas
        rules: [
          {
            name: 'cv-validation-jobs'
            custom: {
              type: 'azure-servicebus'
              identity: bootstrapIdentityResourceId
              metadata: {
                namespace: serviceBusNamespaceName
                queueName: serviceBusQueueName
                messageCount: '1'
              }
            }
          }
        ]
      }
    }
  }
}

resource bootstrapAcrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, bootstrapIdentityPrincipalId, 'acr-pull')
  scope: acr
  properties: {
    roleDefinitionId: acrPullRoleId
    principalId: bootstrapIdentityPrincipalId
    principalType: 'ServicePrincipal'
  }
}

resource apiStorageAccess 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(storage.id, apiApp.name, 'blob-contrib')
  scope: storage
  properties: {
    roleDefinitionId: blobContributorRoleId
    principalId: apiApp.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource workerStorageAccess 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(storage.id, workerApp.name, 'blob-contrib')
  scope: storage
  properties: {
    roleDefinitionId: blobContributorRoleId
    principalId: workerApp.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource apiKeyVaultAccess 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(keyVault.id, apiApp.name, 'kv-secrets')
  scope: keyVault
  properties: {
    roleDefinitionId: keyVaultSecretsUserRoleId
    principalId: apiApp.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource workerKeyVaultAccess 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(keyVault.id, workerApp.name, 'kv-secrets')
  scope: keyVault
  properties: {
    roleDefinitionId: keyVaultSecretsUserRoleId
    principalId: workerApp.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource apiServiceBusSender 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(serviceBus.id, apiApp.name, 'sb-sender')
  scope: serviceBus
  properties: {
    roleDefinitionId: serviceBusSenderRoleId
    principalId: apiApp.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource workerServiceBusReceiver 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(serviceBus.id, workerApp.name, 'sb-receiver')
  scope: serviceBus
  properties: {
    roleDefinitionId: serviceBusReceiverRoleId
    principalId: workerApp.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource bootstrapServiceBusReceiver 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(serviceBus.id, bootstrapIdentityPrincipalId, 'sb-receiver')
  scope: serviceBus
  properties: {
    roleDefinitionId: serviceBusReceiverRoleId
    principalId: bootstrapIdentityPrincipalId
    principalType: 'ServicePrincipal'
  }
}

resource apiAiFoundryAccess 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(aiFoundry.id, apiApp.name, 'cog-user')
  scope: aiFoundry
  properties: {
    roleDefinitionId: cognitiveServicesUserRoleId
    principalId: apiApp.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource workerAiFoundryAccess 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(aiFoundry.id, workerApp.name, 'cog-user')
  scope: aiFoundry
  properties: {
    roleDefinitionId: cognitiveServicesUserRoleId
    principalId: workerApp.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource workerSearchAccess 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(aiSearch.id, workerApp.name, 'search-data')
  scope: aiSearch
  properties: {
    roleDefinitionId: searchDataContributorRoleId
    principalId: workerApp.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

output environmentId string = managedEnvironment.id
output apiAppId string = apiApp.id
output workerAppId string = workerApp.id
output apiPrincipalId string = apiApp.identity.principalId
output workerPrincipalId string = workerApp.identity.principalId
output apiUrl string = 'https://${apiApp.properties.configuration.ingress.fqdn}'
