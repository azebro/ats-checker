param location string

@description('ACR resource name.')
param acrName string

@description('Repository name for the image (e.g. ats-api).')
param imageRepository string

@description('Image tag to build.')
param imageTag string = 'latest'

@description('Path to the Dockerfile relative to the source archive root (GitHub tarballs extract into a subdirectory).')
param dockerfilePath string = 'ats-checker-main/backend/Dockerfile'

@description('Source code archive URL (e.g. GitHub tarball). When empty, build is skipped and the image is assumed to already exist.')
param sourceUrl string = ''

@description('Force rebuild even if the image already exists. Pass utcNow() to always rebuild.')
param forceRebuildToken string = ''

var fullImageName = '${imageRepository}:${imageTag}'
var taskRunName = 'build-${imageRepository}-${take(uniqueString(imageTag, forceRebuildToken, sourceUrl), 8)}'

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: acrName
}

resource acrBuildTask 'Microsoft.ContainerRegistry/registries/taskRuns@2019-06-01-preview' = if (sourceUrl != '') {
  name: taskRunName
  parent: acr
  location: location
  properties: {
    forceUpdateTag: forceRebuildToken
    runRequest: {
      type: 'DockerBuildRequest'
      dockerFilePath: dockerfilePath
      imageNames: [
        fullImageName
      ]
      sourceLocation: sourceUrl
      platform: {
        os: 'Linux'
        architecture: 'amd64'
      }
      isPushEnabled: true
    }
  }
}

output image string = '${acr.properties.loginServer}/${fullImageName}'
