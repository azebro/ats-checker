@allowed([
  'dev'
  'test'
  'prod'
])
param environment string

param location string
param namePrefix string = 'ats'
param tags object = {}

var commonTags = union(tags, {
  project: 'ats-checker'
  environment: environment
})
var workspaceName = '${namePrefix}-log-${environment}'
var retentionInDays = environment == 'prod' ? 90 : 30

resource workspace 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: workspaceName
  location: location
  tags: commonTags
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: retentionInDays
    features: {
      searchVersion: 1
      enableLogAccessUsingOnlyResourcePermissions: true
    }
  }
}

output name string = workspace.name
output workspaceId string = workspace.id
output customerId string = workspace.properties.customerId
output sharedKey string = workspace.listKeys().primarySharedKey

