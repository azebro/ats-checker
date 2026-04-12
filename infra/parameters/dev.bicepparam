using '../main.bicep'

param environment = 'dev'
param location = 'uksouth'

param containerRegistrySku = 'Basic'
param sqlDatabaseSku = 'S0'
param storageSku = 'LRS'
param aiSearchSku = 'free'
param serviceBusSku = 'Basic'
param gpuMode = 'aci-shared'

param apiCpu = '1.0'
param apiMemory = '2Gi'
param workerCpu = '1.0'
param workerMemory = '2Gi'
param apiMinReplicas = 1
param apiMaxReplicas = 2
param workerMinReplicas = 0
param workerMaxReplicas = 3

