[CmdletBinding()]
param(
    [string]$Endpoint = 'http://localhost:4318',
    [string]$Service = 'my-python-service',
    [Alias('Environment')]
    [string]$EnvName = 'dev',
    [string]$Protocol = 'http/protobuf',
    [string]$GrafanaCloudStackId = $env:GRAFANA_CLOUD_STACK_ID,
    [string]$GrafanaCloudApiKey = $env:GRAFANA_CLOUD_API_KEY
)

$ErrorActionPreference = 'Stop'

$defaultGrafanaCloudStackId = ''
$defaultGrafanaCloudApiKey = ''
if (-not $GrafanaCloudStackId) {
    $GrafanaCloudStackId = $defaultGrafanaCloudStackId
}
if (-not $GrafanaCloudApiKey) {
    $GrafanaCloudApiKey = $defaultGrafanaCloudApiKey
}

$env:OTEL_SERVICE_NAME = $Service
$env:OTEL_RESOURCE_ATTRIBUTES = "deployment.environment=$EnvName"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = $Endpoint
$env:OTEL_EXPORTER_OTLP_PROTOCOL = $Protocol
$env:OTEL_LOGS_EXPORTER = 'otlp'
$env:OTEL_TRACES_EXPORTER = 'otlp'
$env:OTEL_METRICS_EXPORTER = 'otlp'
if ($GrafanaCloudStackId) {
    $env:GRAFANA_CLOUD_STACK_ID = $GrafanaCloudStackId
}
if ($GrafanaCloudApiKey) {
    $env:GRAFANA_CLOUD_API_KEY = $GrafanaCloudApiKey
}

Write-Host 'OTel env configured in current PowerShell session:'
Write-Host "  OTEL_SERVICE_NAME=$($env:OTEL_SERVICE_NAME)"
Write-Host "  OTEL_RESOURCE_ATTRIBUTES=$($env:OTEL_RESOURCE_ATTRIBUTES)"
Write-Host "  OTEL_EXPORTER_OTLP_ENDPOINT=$($env:OTEL_EXPORTER_OTLP_ENDPOINT)"
Write-Host "  OTEL_EXPORTER_OTLP_PROTOCOL=$($env:OTEL_EXPORTER_OTLP_PROTOCOL)"
Write-Host "  OTEL_LOGS_EXPORTER=$($env:OTEL_LOGS_EXPORTER)"

if (-not $env:GRAFANA_CLOUD_STACK_ID -or -not $env:GRAFANA_CLOUD_API_KEY) {
    Write-Warning 'Grafana collector credentials are not set. Set GRAFANA_CLOUD_STACK_ID and GRAFANA_CLOUD_API_KEY before starting the collector.'
}
