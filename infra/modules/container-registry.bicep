@allowed([
  'dev'
  'test'
  'prod'
])
param environment string

param location string
param namePrefix string = 'ats'
param tags object = {}

@allowed([
  'Basic'
  'Standard'
  'Premium'
])
param sku string = 'Basic'

param privateEndpointSubnetId string
param privateDnsZoneId string
param enablePrivateEndpoint bool = true

var commonTags = union(tags, {
  project: 'ats-checker'
  environment: environment
})
var uniqueSuffix = substring(uniqueString(resourceGroup().id, environment, 'acr'), 0, 6)
var registryName = toLower('${namePrefix}acr${environment}${uniqueSuffix}')
var supportsPrivateEndpoint = sku == 'Premium'
var privateEndpointEnabled = enablePrivateEndpoint && supportsPrivateEndpoint
var supportsPremiumPolicies = sku == 'Premium'

resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: registryName
  location: location
  tags: commonTags
  sku: {
    name: sku
  }
  properties: {
    adminUserEnabled: false
    publicNetworkAccess: privateEndpointEnabled ? 'Disabled' : 'Enabled'
    networkRuleBypassOptions: 'AzureServices'
    policies: supportsPremiumPolicies ? {
      retentionPolicy: {
        status: 'enabled'
        days: 7
      }
    } : {}
  }
}

resource privateEndpoint 'Microsoft.Network/privateEndpoints@2023-11-01' = if (privateEndpointEnabled) {
  name: 'pe-${registry.name}'
  location: location
  tags: commonTags
  properties: {
    subnet: {
      id: privateEndpointSubnetId
    }
    privateLinkServiceConnections: [
      {
        name: 'registry'
        properties: {
          privateLinkServiceId: registry.id
          groupIds: [
            'registry'
          ]
        }
      }
    ]
  }
}

resource privateDnsZoneGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2023-11-01' = if (privateEndpointEnabled) {
  parent: privateEndpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'acr'
        properties: {
          privateDnsZoneId: privateDnsZoneId
        }
      }
    ]
  }
}

output name string = registry.name
output resourceId string = registry.id
output loginServer string = registry.properties.loginServer
output privateEndpointEnabled bool = privateEndpointEnabled
