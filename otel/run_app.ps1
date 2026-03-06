[CmdletBinding()]
param(
    [string]$ScriptPath = 'src\python_errors.py',
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$ScriptArgs
)

$ErrorActionPreference = 'Stop'

if (-not $ScriptArgs -or $ScriptArgs.Count -eq 0) {
    $ScriptArgs = @('--case', '0')
}

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $ScriptDir
$pythonBin = Join-Path $RepoRoot '.venv\Scripts\python.exe'

if (-not (Test-Path $pythonBin)) {
    throw 'No Windows venv found at .venv\Scripts\python.exe. Run .\run_all.ps1 first.'
}

. (Join-Path $RepoRoot 'otel_env.ps1')

$targetScript = Join-Path $RepoRoot $ScriptPath
if (-not (Test-Path $targetScript)) {
    throw "Target script not found: $targetScript"
}

Push-Location (Split-Path -Parent $targetScript)
try {
    & $pythonBin (Split-Path -Leaf $targetScript) @ScriptArgs
}
finally {
    Pop-Location
}
