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
  'free'
  'basic'
  'standard'
])
param sku string = 'free'

param privateEndpointSubnetId string
param privateDnsZoneId string
param enablePrivateEndpoint bool = true

var commonTags = union(tags, {
  project: 'ats-checker'
  environment: environment
})
var uniqueSuffix = substring(uniqueString(resourceGroup().id, environment, 'search'), 0, 6)
var searchName = toLower('${namePrefix}-search-${environment}-${uniqueSuffix}')
var privateEndpointEnabled = enablePrivateEndpoint && toLower(sku) != 'free'

resource search 'Microsoft.Search/searchServices@2023-11-01' = {
  name: searchName
  location: location
  tags: commonTags
  sku: {
    name: sku
  }
  properties: {
    publicNetworkAccess: privateEndpointEnabled ? 'disabled' : 'enabled'
    replicaCount: 1
    partitionCount: 1
    disableLocalAuth: false
    semanticSearch: sku == 'free' ? 'disabled' : 'standard'
  }
}

resource privateEndpoint 'Microsoft.Network/privateEndpoints@2023-11-01' = if (privateEndpointEnabled) {
  name: 'pe-${search.name}'
  location: location
  tags: commonTags
  properties: {
    subnet: {
      id: privateEndpointSubnetId
    }
    privateLinkServiceConnections: [
      {
        name: 'search'
        properties: {
          privateLinkServiceId: search.id
          groupIds: [
            'searchService'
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
        name: 'search'
        properties: {
          privateDnsZoneId: privateDnsZoneId
        }
      }
    ]
  }
}

output name string = search.name
output resourceId string = search.id
output endpoint string = 'https://${search.name}.search.windows.net'
output privateEndpointEnabled bool = privateEndpointEnabled

