using '../main.bicep'

param environment = 'dev'
param location = 'uksouth'

param containerRegistrySku = 'Basic'
param sqlDatabaseSku = 'S0'
param storageSku = 'LRS'
param aiSearchSku = 'free'
param serviceBusSku = 'Basic'
param gpuMode = 'aci-shared'

param apiCpu = '0.25'
param apiMemory = '0.5Gi'
param workerCpu = '0.5'
param workerMemory = '1Gi'
param apiMinReplicas = 1
param apiMaxReplicas = 2
param workerMinReplicas = 0
param workerMaxReplicas = 3

