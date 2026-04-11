using '../main.bicep'

param environment = 'prod'
param location = 'uksouth'

param containerRegistrySku = 'Premium'
param sqlDatabaseSku = 'S1'
param storageSku = 'GRS'
param aiSearchSku = 'basic'
param serviceBusSku = 'Standard'
param gpuMode = 'vm-dedicated'

param apiCpu = '1'
param apiMemory = '2Gi'
param workerCpu = '2'
param workerMemory = '4Gi'
param apiMinReplicas = 2
param apiMaxReplicas = 5
param workerMinReplicas = 1
param workerMaxReplicas = 10

