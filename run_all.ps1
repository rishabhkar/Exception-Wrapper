[CmdletBinding()]
param(
    [switch]$SkipCollector,
    [string]$CollectorPath
)

$ErrorActionPreference = 'Stop'

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

function Info {
    param([string]$Message)
    Write-Host "[otel_setup] $Message"
}

function Resolve-CollectorPath {
    param([string]$RequestedPath)

    if ($RequestedPath) {
        return (Resolve-Path -Path $RequestedPath).Path
    }

    $localCandidates = @(
        (Join-Path $ScriptDir '.tools\otelcol-contrib\otelcol-contrib.exe'),
        (Join-Path $ScriptDir '.tools\otelcol-contrib.exe'),
        (Join-Path $ScriptDir 'otelcol-contrib.exe')
    )
    foreach ($candidate in $localCandidates) {
        if (Test-Path $candidate) {
            return (Resolve-Path -Path $candidate).Path
        }
    }

    $collectorCommand = Get-Command otelcol-contrib.exe -ErrorAction SilentlyContinue
    if (-not $collectorCommand) {
        $collectorCommand = Get-Command otelcol-contrib -ErrorAction SilentlyContinue
    }

    if ($collectorCommand) {
        return $collectorCommand.Source
    }

    return $null
}

function Install-WindowsCollector {
    $collectorVersion = '0.96.0'
    $toolDir = Join-Path $ScriptDir '.tools\otelcol-contrib'
    $archiveCandidates = @(
        "https://github.com/open-telemetry/opentelemetry-collector-releases/releases/download/v$collectorVersion/otelcol-contrib_${collectorVersion}_windows_amd64.zip",
        "https://github.com/open-telemetry/opentelemetry-collector-releases/releases/download/v$collectorVersion/otelcol-contrib_${collectorVersion}_windows_amd64.tar.gz"
    )

    $existingExe = Get-ChildItem -Path $toolDir -Filter 'otelcol-contrib.exe' -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($existingExe) {
        return $existingExe.FullName
    }

    New-Item -ItemType Directory -Force -Path $toolDir | Out-Null
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

    foreach ($archiveUrl in $archiveCandidates) {
        $archiveName = Split-Path -Leaf $archiveUrl
        $archivePath = Join-Path $toolDir $archiveName

        try {
            Info "Downloading Windows collector: $archiveName"
            Invoke-WebRequest -Uri $archiveUrl -OutFile $archivePath -UseBasicParsing

            if ($archiveName -like '*.zip') {
                Expand-Archive -Path $archivePath -DestinationPath $toolDir -Force
            }
            else {
                tar -xf $archivePath -C $toolDir
            }

            $downloadedExe = Get-ChildItem -Path $toolDir -Filter 'otelcol-contrib.exe' -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($downloadedExe) {
                return $downloadedExe.FullName
            }
        }
        catch {
            Remove-Item -Path $archivePath -Force -ErrorAction SilentlyContinue
        }
    }

    throw 'Failed to download a Windows otelcol-contrib.exe. Check internet access or rerun with -CollectorPath C:\path\to\otelcol-contrib.exe.'
}

$pythonBin = Join-Path $ScriptDir '.venv\Scripts\python.exe'
if (-not (Test-Path $pythonBin)) {
    Info 'No .venv found. Creating one.'

    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 -m venv .venv
    }
    elseif (Get-Command python -ErrorAction SilentlyContinue) {
        & python -m venv .venv
    }
    else {
        throw 'Python not found. Install Python 3 and rerun this script.'
    }
}

$pythonBin = Join-Path $ScriptDir '.venv\Scripts\python.exe'
if (-not (Test-Path $pythonBin)) {
    throw "Virtual environment is missing: $pythonBin"
}

Info "Using python: $(& $pythonBin --version 2>&1)"

Info 'Installing deps from requirements.txt'
& $pythonBin -m pip install -U pip
& $pythonBin -m pip install -r requirements.txt

Info 'Installing runtime deps (pillow, numpy)'
& $pythonBin -m pip install pillow numpy

. (Join-Path $ScriptDir 'otel_env.ps1')

if ($SkipCollector) {
    Info 'Skipping collector startup.'
    return
}

$resolvedCollectorPath = Resolve-CollectorPath -RequestedPath $CollectorPath
if (-not $resolvedCollectorPath) {
    $linuxArchive = Join-Path $ScriptDir 'otelcol-contrib_0.96.0_linux_amd64.tar.gz'
    if (Test-Path $linuxArchive) {
        Write-Warning 'A Linux collector archive is present in the repo, but it cannot run from native Windows PowerShell. Downloading the Windows build instead.'
    }

    $resolvedCollectorPath = Install-WindowsCollector
}

Info 'Starting OTel collector (foreground). Stop with Ctrl+C.'
Info 'Collector logs will also be written to: logs\collector.log'

$logDir = Join-Path $ScriptDir 'logs'
$logFile = Join-Path $logDir 'collector.log'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

& (Join-Path $ScriptDir 'otel\run_collector.ps1') -CollectorPath $resolvedCollectorPath 2>&1 | Tee-Object -FilePath $logFile
