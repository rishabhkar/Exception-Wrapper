[CmdletBinding()]
param(
    [string]$ConfigFile = (Join-Path $PSScriptRoot 'otel-collector-config.yaml'),
    [string]$CollectorPath
)

$ErrorActionPreference = 'Stop'

if (-not $env:GRAFANA_CLOUD_STACK_ID -or -not $env:GRAFANA_CLOUD_API_KEY) {
    throw "Missing Grafana env vars. Dot-source .\otel_env.ps1 first or set GRAFANA_CLOUD_STACK_ID and GRAFANA_CLOUD_API_KEY."
}

if (-not (Test-Path $ConfigFile)) {
    throw "Can't find collector config: $ConfigFile"
}

if ($CollectorPath) {
    $CollectorPath = (Resolve-Path -Path $CollectorPath).Path
}
else {
    $collectorCommand = Get-Command otelcol-contrib.exe -ErrorAction SilentlyContinue
    if (-not $collectorCommand) {
        $collectorCommand = Get-Command otelcol-contrib -ErrorAction SilentlyContinue
    }

    if ($collectorCommand) {
        $CollectorPath = $collectorCommand.Source
    }
}

if (-not $CollectorPath) {
    throw 'No Windows otelcol-contrib(.exe) was found. Install it and add it to PATH, or rerun with -CollectorPath C:\path\to\otelcol-contrib.exe.'
}

Write-Host 'Starting collector on 0.0.0.0:4317 (gRPC) and 0.0.0.0:4318 (HTTP)...'
Write-Host "Using config: $ConfigFile"
Write-Host "Using collector: $CollectorPath"

$commandLine = ('"{0}" --config "{1}" 2>&1' -f $CollectorPath, $ConfigFile)
& $env:ComSpec /d /c $commandLine
if ($LASTEXITCODE -ne 0) {
    throw "Collector exited with code $LASTEXITCODE"
}
