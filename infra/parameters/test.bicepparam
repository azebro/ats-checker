using '../main.bicep'

param environment = 'test'
param location = 'uksouth'

param containerRegistrySku = 'Standard'
param sqlDatabaseSku = 'S0'
param storageSku = 'LRS'
param aiSearchSku = 'free'
param serviceBusSku = 'Basic'
param gpuMode = 'aci-shared'

param apiCpu = '0.5'
param apiMemory = '1Gi'
param workerCpu = '1'
param workerMemory = '2Gi'
param apiMinReplicas = 1
param apiMaxReplicas = 2
param workerMinReplicas = 0
param workerMaxReplicas = 4

