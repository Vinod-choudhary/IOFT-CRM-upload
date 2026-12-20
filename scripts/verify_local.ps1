$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root 'backend'
$Frontend = Join-Path $Root 'frontend'
$Python = Join-Path $Backend '.venv\Scripts\python.exe'
$LogDir = Join-Path $Root 'verification-logs'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$Log = Join-Path $LogDir "verify-$Stamp.log"

function Invoke-Check([string]$Name, [scriptblock]$Action) {
    Write-Host "`n===== $Name =====" -ForegroundColor Cyan
    "`n===== $Name =====" | Out-File -FilePath $Log -Append -Encoding utf8
    & $Action 2>&1 | Tee-Object -FilePath $Log -Append
    if ($LASTEXITCODE -ne 0) {
        throw "$Name failed with exit code $LASTEXITCODE. See $Log"
    }
}

if (-not (Test-Path $Python)) {
    throw "Project virtual environment not found at $Python. Create/repair backend\.venv using backend\requirements.txt before running this script. No global Python will be substituted."
}
if (-not (Test-Path (Join-Path $Backend '.env'))) {
    Write-Warning 'backend\.env was not found. Runtime tests may fail if DATABASE_URL and SECRET_KEY are not supplied in the current environment.'
}

Push-Location $Backend
try {
    Invoke-Check 'Python version' { & $Python --version }
    Invoke-Check 'Declared dependency availability' { & $Python -m pip check }
    Invoke-Check 'Python compilation' { & $Python -m compileall -q app migrations tests }
    Invoke-Check 'Alembic migration heads (read-only)' { & $Python -m alembic heads }
    $PreviousDatabaseUrl = $env:DATABASE_URL
    $PreviousSecretKey = $env:SECRET_KEY
    try {
        # Test-only settings keep pytest isolated from the developer's PostgreSQL database.
        $env:DATABASE_URL = 'sqlite:///./ioft_rbac_test.db'
        $env:SECRET_KEY = 'local-test-only-secret-key-change-before-use-123456'
        Invoke-Check 'Backend test suite (isolated SQLite test database)' { & $Python -m pytest -q }
    }
    finally {
        if ($null -eq $PreviousDatabaseUrl) { Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue } else { $env:DATABASE_URL = $PreviousDatabaseUrl }
        if ($null -eq $PreviousSecretKey) { Remove-Item Env:SECRET_KEY -ErrorAction SilentlyContinue } else { $env:SECRET_KEY = $PreviousSecretKey }
    }
}
finally { Pop-Location }

if (-not (Test-Path (Join-Path $Frontend 'node_modules'))) {
    throw 'frontend\node_modules is missing. Run npm ci inside frontend before running the frontend build.'
}
Push-Location $Frontend
try {
    Invoke-Check 'Frontend production build' { npm run build }
}
finally { Pop-Location }

Write-Host "`nAll local verification commands completed. Log: $Log" -ForegroundColor Green
