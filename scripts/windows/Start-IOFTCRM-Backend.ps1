[CmdletBinding()]
param(
    [string]$ProjectRoot = "C:\IOFT-CRM\app",
    [string]$HostAddress = "127.0.0.1",
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$BackendRoot = Join-Path $ProjectRoot "backend"
$Python = Join-Path $BackendRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    throw "Backend virtual-environment Python was not found: $Python"
}
if (-not (Test-Path (Join-Path $BackendRoot "app\main.py"))) {
    throw "FastAPI application was not found under $BackendRoot"
}

Set-Location $BackendRoot
$env:PYTHONPATH = $BackendRoot

# Keep exactly one worker: application lifespan starts reminder, expiry and
# email-outbox background tasks. Multiple workers would duplicate those jobs.
& $Python -m uvicorn app.main:app --host $HostAddress --port $Port --workers 1
exit $LASTEXITCODE
