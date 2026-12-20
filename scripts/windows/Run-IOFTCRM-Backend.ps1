[CmdletBinding()]
param(
    [string]$ProjectRoot = "C:\IOFT-CRM\app",
    [string]$LogDirectory = "C:\IOFT-CRM\data\logs",
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"

$BackendRoot = Join-Path $ProjectRoot "backend"
$Python = Join-Path $BackendRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    throw "Python environment missing: $Python"
}

if (-not (Test-Path (Join-Path $BackendRoot "app\main.py"))) {
    throw "FastAPI application missing."
}

New-Item -ItemType Directory -Force -Path $LogDirectory | Out-Null

$stdout = Join-Path $LogDirectory "backend-startup.log"
$stderr = Join-Path $LogDirectory "backend-startup-error.log"

Set-Location $BackendRoot
$env:PYTHONPATH = $BackendRoot
$env:LOG_STORAGE_DIR = $LogDirectory

while ($true) {
    $started = Get-Date

    "[$started] Starting IOFT CRM backend." |
        Add-Content $stdout

    & $Python -m uvicorn app.main:app `
        --host 127.0.0.1 `
        --port $Port `
        --workers 1 `
        1>> $stdout 2>> $stderr

    $exitCode = $LASTEXITCODE

    "[$(Get-Date)] Backend exited with code $exitCode." |
        Add-Content $stderr

    Start-Sleep -Seconds 10
}
