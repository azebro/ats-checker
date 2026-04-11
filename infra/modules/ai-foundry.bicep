@allowed([
  'dev'
  'test'
  'prod'
])
param environment string

param location string
param namePrefix string = 'ats'
param tags object = {}
param privateEndpointSubnetId string
param privateDnsZoneId string
param enablePrivateEndpoint bool = true

var commonTags = union(tags, {
  project: 'ats-checker'
  environment: environment
  component: 'ai-foundry'
})
var uniqueSuffix = substring(uniqueString(resourceGroup().id, environment, 'foundry'), 0, 6)
var foundryName = toLower('${namePrefix}-foundry-${environment}-${uniqueSuffix}')

// This creates the Azure AI Services/Foundry account shell. Model deployments and project-level
// configuration are intentionally handled separately after infra bootstrap.
resource foundry 'Microsoft.CognitiveServices/accounts@2023-05-01' = {
  name: foundryName
  location: location
  tags: commonTags
  kind: 'AIServices'
  sku: {
    name: 'S0'
  }
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    customSubDomainName: foundryName
    publicNetworkAccess: enablePrivateEndpoint ? 'Disabled' : 'Enabled'
    disableLocalAuth: true
    networkAcls: {
      defaultAction: enablePrivateEndpoint ? 'Deny' : 'Allow'
    }
  }
}

resource privateEndpoint 'Microsoft.Network/privateEndpoints@2023-11-01' = if (enablePrivateEndpoint) {
  name: 'pe-${foundry.name}'
  location: location
  tags: commonTags
  properties: {
    subnet: {
      id: privateEndpointSubnetId
    }
    privateLinkServiceConnections: [
      {
        name: 'foundry'
        properties: {
          privateLinkServiceId: foundry.id
          groupIds: [
            'account'
          ]
        }
      }
    ]
  }
}

resource privateDnsZoneGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2023-11-01' = if (enablePrivateEndpoint) {
  parent: privateEndpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'cognitiveservices'
        properties: {
          privateDnsZoneId: privateDnsZoneId
        }
      }
    ]
  }
}

output name string = foundry.name
output resourceId string = foundry.id
output endpoint string = foundry.properties.endpoint

