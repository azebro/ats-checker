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

param queueName string = 'cv-validation-jobs'
param privateEndpointSubnetId string
param privateDnsZoneId string
param enablePrivateEndpoint bool = true

var commonTags = union(tags, {
  project: 'ats-checker'
  environment: environment
})
var uniqueSuffix = substring(uniqueString(resourceGroup().id, environment, 'sb'), 0, 6)
var namespaceName = toLower('${namePrefix}-sb-${environment}-${uniqueSuffix}')
var privateEndpointEnabled = enablePrivateEndpoint && sku == 'Premium'

resource namespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' = {
  name: namespaceName
  location: location
  tags: commonTags
  sku: {
    name: sku
    tier: sku
    capacity: sku == 'Premium' ? 1 : 0
  }
  properties: {
    publicNetworkAccess: privateEndpointEnabled ? 'Disabled' : 'Enabled'
    minimumTlsVersion: '1.2'
    disableLocalAuth: false
  }
}

resource queue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: namespace
  name: queueName
  properties: {
    deadLetteringOnMessageExpiration: true
    lockDuration: 'PT30S'
    maxDeliveryCount: 3
    maxSizeInMegabytes: 1024
    enablePartitioning: sku != 'Basic'
    requiresDuplicateDetection: false
  }
}

resource privateEndpoint 'Microsoft.Network/privateEndpoints@2023-11-01' = if (privateEndpointEnabled) {
  name: 'pe-${namespace.name}'
  location: location
  tags: commonTags
  properties: {
    subnet: {
      id: privateEndpointSubnetId
    }
    privateLinkServiceConnections: [
      {
        name: 'servicebus'
        properties: {
          privateLinkServiceId: namespace.id
          groupIds: [
            'namespace'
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
        name: 'servicebus'
        properties: {
          privateDnsZoneId: privateDnsZoneId
        }
      }
    ]
  }
}

output namespaceName string = namespace.name
output resourceId string = namespace.id
output fullyQualifiedNamespace string = '${namespace.name}.servicebus.windows.net'
output queueName string = last(split(queue.name, '/'))
output privateEndpointEnabled bool = privateEndpointEnabled
