@allowed([
  'dev'
  'test'
  'prod'
])
param environment string

param location string
param namePrefix string = 'ats'
param tags object = {}

param managedEnvironmentId string
param acrLoginServer string
param bootstrapIdentityResourceId string
param apiUrl string
param frontendImageRepository string = 'ats-frontend'
param imageTag string = 'latest'
param frontendCpu string = '0.25'
param frontendMemory string = '0.5Gi'
param frontendMinReplicas int = 1
param frontendMaxReplicas int = 3

var commonTags = union(tags, {
  project: 'ats-checker'
  environment: environment
})
var frontendAppName = '${namePrefix}-frontend-${environment}'

resource frontendApp 'Microsoft.App/containerApps@2024-10-02-preview' = {
  name: frontendAppName
  location: location
  tags: commonTags
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${bootstrapIdentityResourceId}': {}
    }
  }
  properties: {
    managedEnvironmentId: managedEnvironmentId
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
        targetPort: 3000
        transport: 'Auto'
        allowInsecure: false
      }
    }
    template: {
      containers: [
        {
          name: 'frontend'
          image: '${acrLoginServer}/${frontendImageRepository}:${imageTag}'
          resources: {
            cpu: json(frontendCpu)
            memory: frontendMemory
          }
          env: [
            {
              name: 'API_URL'
              value: apiUrl
            }
            {
              name: 'NODE_ENV'
              value: 'production'
            }
            {
              name: 'HOSTNAME'
              value: '0.0.0.0'
            }
          ]
          probes: [
            {
              type: 'Startup'
              httpGet: {
                path: '/'
                port: 3000
              }
              initialDelaySeconds: 3
              periodSeconds: 5
              failureThreshold: 10
            }
            {
              type: 'Liveness'
              httpGet: {
                path: '/'
                port: 3000
              }
              initialDelaySeconds: 10
              periodSeconds: 30
            }
            {
              type: 'Readiness'
              httpGet: {
                path: '/'
                port: 3000
              }
              initialDelaySeconds: 5
              periodSeconds: 10
            }
          ]
        }
      ]
      scale: {
        minReplicas: frontendMinReplicas
        maxReplicas: frontendMaxReplicas
      }
    }
  }
}

output frontendAppId string = frontendApp.id
output frontendUrl string = 'https://${frontendApp.properties.configuration.ingress.fqdn}'
