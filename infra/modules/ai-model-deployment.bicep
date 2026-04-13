@description('Name of the existing AI Foundry / Cognitive Services account.')
param accountName string

@description('OpenAI model to deploy (e.g. gpt-4o, gpt-5.3-chat).')
param modelName string

@description('Model version. Leave empty for the latest default version.')
param modelVersion string = ''

@description('Logical deployment name used by the application to reference this model.')
param deploymentName string

@description('Provisioned throughput capacity in thousands of tokens per minute.')
param modelCapacity int = 10

resource account 'Microsoft.CognitiveServices/accounts@2024-10-01' existing = {
  name: accountName
}

resource modelDeployment 'Microsoft.CognitiveServices/accounts/deployments@2024-10-01' = {
  parent: account
  name: deploymentName
  sku: {
    name: 'Standard'
    capacity: modelCapacity
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: modelName
      version: !empty(modelVersion) ? modelVersion : null
    }
    versionUpgradeOption: 'OnceNewDefaultVersionAvailable'
  }
}

@description('The logical deployment name for use in AZURE_OPENAI_DEPLOYMENT.')
output deploymentName string = modelDeployment.name
