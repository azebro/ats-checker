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
  'aci-shared'
  'vm-dedicated'
])
param gpuMode string = 'aci-shared'

param subnetId string
param userAssignedIdentityId string

var commonTags = union(tags, {
  project: 'ats-checker'
  environment: environment
})
var gpuName = '${namePrefix}-gpu-${environment}'
var deployAci = gpuMode == 'aci-shared'

resource gpuContainerGroup 'Microsoft.ContainerInstance/containerGroups@2023-05-01' = if (deployAci) {
  name: gpuName
  location: location
  tags: commonTags
  identity: {
    type: 'SystemAssigned, UserAssigned'
    userAssignedIdentities: {
      '${userAssignedIdentityId}': {}
    }
  }
  properties: {
    osType: 'Linux'
    restartPolicy: 'Always'
    subnetIds: [
      {
        id: subnetId
      }
    ]
    ipAddress: {
      type: 'Private'
      ports: [
        {
          port: 8080
          protocol: 'TCP'
        }
      ]
    }
    containers: [
      {
        name: 'ocr-worker'
        properties: {
          image: 'mcr.microsoft.com/azurelinux/base/core:3.0'
          command: [
            '/bin/sh'
            '-c'
            'while true; do sleep 300; done'
          ]
          resources: {
            requests: {
              cpu: 1
              memoryInGB: 2
            }
          }
          ports: [
            {
              port: 8080
              protocol: 'TCP'
            }
          ]
          environmentVariables: [
            {
              name: 'GPU_MODE'
              value: gpuMode
            }
          ]
        }
      }
    ]
  }
}

output gpuComputeId string = deployAci ? gpuContainerGroup!.id : 'placeholder://${gpuName}'
output endpoint string = deployAci ? 'http://${gpuContainerGroup!.properties.ipAddress.ip}:8080' : 'vm-placeholder://${gpuName}'
output mode string = gpuMode
output note string = deployAci ? 'Shared Azure Container Instance provisioned for OCR workloads.' : 'Prod GPU VM intentionally left as a placeholder; swap in an NC-series VM module when the CUDA image is ready.'
