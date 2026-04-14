@allowed([
  'dev'
  'test'
  'prod'
])
param environment string

param location string
param namePrefix string = 'ats'
param tags object = {}
param vnetAddressSpace string = '10.42.0.0/16'
param containerAppsSubnetPrefix string = '10.42.0.0/23'
param gpuSubnetPrefix string = '10.42.2.0/24'
param dataSubnetPrefix string = '10.42.3.0/24'
param privateEndpointSubnetPrefix string = '10.42.4.0/24'

@allowed([
  'aci-shared'
  'vm-dedicated'
])
param gpuMode string = 'aci-shared'

var commonTags = union(tags, {
  project: 'ats-checker'
  environment: environment
})
var vnetName = '${namePrefix}-vnet-${environment}'
var gpuNsgName = '${namePrefix}-gpu-nsg-${environment}'
var dataNsgName = '${namePrefix}-data-nsg-${environment}'
var privateDnsZones = [
  {
    key: 'sql'
    name: 'privatelink${az.environment().suffixes.sqlServerHostname}'
  }
  {
    key: 'acr'
    name: 'privatelink.azurecr.io'
  }
  {
    key: 'aiFoundry'
    name: 'privatelink.cognitiveservices.azure.com'
  }
  {
    key: 'search'
    name: 'privatelink.search.windows.net'
  }
  {
    key: 'serviceBus'
    name: 'privatelink.servicebus.windows.net'
  }
  {
    key: 'keyVault'
    name: 'privatelink.vaultcore.azure.net'
  }
  {
    key: 'blob'
    name: 'privatelink.blob.${az.environment().suffixes.storage}'
  }
]

resource gpuNsg 'Microsoft.Network/networkSecurityGroups@2023-11-01' = {
  name: gpuNsgName
  location: location
  tags: commonTags
  properties: {
    securityRules: [
      {
        name: 'AllowVnetInbound'
        properties: {
          priority: 100
          access: 'Allow'
          direction: 'Inbound'
          protocol: '*'
          sourcePortRange: '*'
          destinationPortRange: '*'
          sourceAddressPrefix: 'VirtualNetwork'
          destinationAddressPrefix: 'VirtualNetwork'
        }
      }
      {
        name: 'DenyInternetInbound'
        properties: {
          priority: 4000
          access: 'Deny'
          direction: 'Inbound'
          protocol: '*'
          sourcePortRange: '*'
          destinationPortRange: '*'
          sourceAddressPrefix: 'Internet'
          destinationAddressPrefix: '*'
        }
      }
    ]
  }
}

resource dataNsg 'Microsoft.Network/networkSecurityGroups@2023-11-01' = {
  name: dataNsgName
  location: location
  tags: commonTags
  properties: {
    securityRules: [
      {
        name: 'AllowVnetInbound'
        properties: {
          priority: 100
          access: 'Allow'
          direction: 'Inbound'
          protocol: '*'
          sourcePortRange: '*'
          destinationPortRange: '*'
          sourceAddressPrefix: 'VirtualNetwork'
          destinationAddressPrefix: 'VirtualNetwork'
        }
      }
      {
        name: 'DenyInternetInbound'
        properties: {
          priority: 4000
          access: 'Deny'
          direction: 'Inbound'
          protocol: '*'
          sourcePortRange: '*'
          destinationPortRange: '*'
          sourceAddressPrefix: 'Internet'
          destinationAddressPrefix: '*'
        }
      }
    ]
  }
}

resource vnet 'Microsoft.Network/virtualNetworks@2023-11-01' = {
  name: vnetName
  location: location
  tags: commonTags
  properties: {
    addressSpace: {
      addressPrefixes: [
        vnetAddressSpace
      ]
    }
    subnets: [
      {
        name: 'container-apps'
        properties: {
          addressPrefix: containerAppsSubnetPrefix
          delegations: [
            {
              name: 'container-apps-delegation'
              properties: {
                serviceName: 'Microsoft.App/environments'
              }
            }
          ]
        }
      }
      {
        name: 'gpu'
        properties: {
          addressPrefix: gpuSubnetPrefix
          networkSecurityGroup: {
            id: gpuNsg.id
          }
          delegations: gpuMode == 'aci-shared' ? [
            {
              name: 'container-instances-delegation'
              properties: {
                serviceName: 'Microsoft.ContainerInstance/containerGroups'
              }
            }
          ] : []
        }
      }
      {
        name: 'data'
        properties: {
          addressPrefix: dataSubnetPrefix
          networkSecurityGroup: {
            id: dataNsg.id
          }
        }
      }
      {
        name: 'private-endpoints'
        properties: {
          addressPrefix: privateEndpointSubnetPrefix
          privateEndpointNetworkPolicies: 'Disabled'
        }
      }
    ]
  }
}

resource dnsZones 'Microsoft.Network/privateDnsZones@2020-06-01' = [for zone in privateDnsZones: {
  name: zone.name
  location: 'global'
  tags: commonTags
}]

resource dnsLinks 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = [for (zone, index) in privateDnsZones: {
  parent: dnsZones[index]
  name: '${vnetName}-link'
  location: 'global'
  properties: {
    virtualNetwork: {
      id: vnet.id
    }
    registrationEnabled: false
  }
}]

output vnetId string = vnet.id
output containerAppsSubnetId string = '${vnet.id}/subnets/container-apps'
output gpuSubnetId string = '${vnet.id}/subnets/gpu'
output dataSubnetId string = '${vnet.id}/subnets/data'
output privateEndpointSubnetId string = '${vnet.id}/subnets/private-endpoints'
output privateDnsZoneIds object = {
  sql: dnsZones[0].id
  acr: dnsZones[1].id
  aiFoundry: dnsZones[2].id
  search: dnsZones[3].id
  serviceBus: dnsZones[4].id
  keyVault: dnsZones[5].id
  blob: dnsZones[6].id
}

