@allowed([
  'dev'
  'test'
  'prod'
])
param environment string

param location string
param namePrefix string = 'ats'
param tags object = {}

@description('Object ID of the Managed Identity that will be the Entra admin for SQL.')
param sqlEntraAdminObjectId string

@description('Display name of the Managed Identity for Entra admin.')
param sqlEntraAdminName string

@allowed([
  'S0'
  'S1'
  'S2'
])
param databaseSku string = 'S0'

param privateEndpointSubnetId string
param privateDnsZoneId string
param enablePrivateEndpoint bool = true
param logAnalyticsWorkspaceId string = ''
param enableLock bool = false

var commonTags = union(tags, {
  project: 'ats-checker'
  environment: environment
})
var uniqueSuffix = substring(uniqueString(resourceGroup().id, environment, 'sql'), 0, 6)
var sqlServerName = toLower('${namePrefix}-sql-${environment}-${uniqueSuffix}')
var databaseName = '${namePrefix}-db-${environment}'
var databaseTier = startsWith(databaseSku, 'S') ? 'Standard' : 'GeneralPurpose'

resource sqlServer 'Microsoft.Sql/servers@2023-08-01-preview' = {
  name: sqlServerName
  location: location
  tags: commonTags
  properties: {
    version: '12.0'
    publicNetworkAccess: enablePrivateEndpoint ? 'Disabled' : 'Enabled'
    minimalTlsVersion: '1.2'
    administrators: {
      administratorType: 'ActiveDirectory'
      login: sqlEntraAdminName
      sid: sqlEntraAdminObjectId
      tenantId: tenant().tenantId
      azureADOnlyAuthentication: true
      principalType: 'Application'
    }
  }
}

resource database 'Microsoft.Sql/servers/databases@2022-05-01-preview' = {
  parent: sqlServer
  name: databaseName
  location: location
  tags: commonTags
  sku: {
    name: databaseSku
    tier: databaseTier
  }
  properties: {
    collation: 'SQL_Latin1_General_CP1_CI_AS'
    zoneRedundant: false
    readScale: 'Disabled'
  }
}

resource privateEndpoint 'Microsoft.Network/privateEndpoints@2023-11-01' = if (enablePrivateEndpoint) {
  name: 'pe-${sqlServer.name}'
  location: location
  tags: commonTags
  properties: {
    subnet: {
      id: privateEndpointSubnetId
    }
    privateLinkServiceConnections: [
      {
        name: 'sql'
        properties: {
          privateLinkServiceId: sqlServer.id
          groupIds: [
            'sqlServer'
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
        name: 'sql'
        properties: {
          privateDnsZoneId: privateDnsZoneId
        }
      }
    ]
  }
}

resource sqlDiagnostics 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = if (logAnalyticsWorkspaceId != '') {
  name: 'diag-${databaseName}'
  scope: database
  properties: {
    workspaceId: logAnalyticsWorkspaceId
    logs: [
      {
        categoryGroup: 'allLogs'
        enabled: true
      }
    ]
    metrics: [
      {
        category: 'Basic'
        enabled: true
      }
    ]
  }
}

resource sqlLock 'Microsoft.Authorization/locks@2020-05-01' = if (enableLock) {
  name: 'lock-${sqlServer.name}'
  scope: sqlServer
  properties: {
    level: 'CanNotDelete'
    notes: 'Prevent accidental deletion of production SQL Server.'
  }
}

output serverName string = sqlServer.name
output fullyQualifiedDomainName string = sqlServer.properties.fullyQualifiedDomainName
output serverResourceId string = sqlServer.id
output databaseName string = last(split(database.name, '/'))
output databaseResourceId string = database.id
