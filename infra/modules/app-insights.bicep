@allowed([
  'dev'
  'test'
  'prod'
])
param environment string

param location string
param namePrefix string = 'ats'
param tags object = {}
param logAnalyticsWorkspaceId string

var commonTags = union(tags, {
  project: 'ats-checker'
  environment: environment
})
var appInsightsName = '${namePrefix}-appi-${environment}'

resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: appInsightsName
  location: location
  tags: commonTags
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logAnalyticsWorkspaceId
    IngestionMode: 'LogAnalytics'
    DisableLocalAuth: false
  }
}

output name string = appInsights.name
output resourceId string = appInsights.id
output connectionString string = appInsights.properties.ConnectionString

