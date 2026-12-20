[CmdletBinding()]
param(
    [string]$ProjectRoot = "",
    [string]$OutputDirectory = ""
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
}
else {
    $ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path
}

if ([string]::IsNullOrWhiteSpace($OutputDirectory)) {
    $OutputDirectory = Join-Path (Split-Path $ProjectRoot -Parent) 'IOFT-CRM-Releases'
}

$FrontendDist = Join-Path $ProjectRoot 'frontend\dist'
$WebConfig = Join-Path $ProjectRoot 'deployment\windows\web.config'
$BackendRequirements = Join-Path $ProjectRoot 'backend\requirements.txt'
$Runbook = Join-Path $ProjectRoot 'deployment\windows\PRODUCTION-DEPLOYMENT-RUNBOOK.md'
$SafeTemplate = Join-Path $ProjectRoot 'deployment\windows\.env.production.example'

foreach ($RequiredSource in @($FrontendDist, $WebConfig, $BackendRequirements, $Runbook, $SafeTemplate)) {
    if (-not (Test-Path -LiteralPath $RequiredSource)) {
        throw "Required release source is missing: $RequiredSource"
    }
}

if (-not (Test-Path -LiteralPath (Join-Path $FrontendDist 'index.html') -PathType Leaf)) {
    throw "Frontend production build is missing index.html. Run 'npm run build' from the frontend directory."
}

$Timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$Stage = Join-Path $env:TEMP "IOFT-CRM-Release-$Timestamp"
$Release = Join-Path $OutputDirectory "IOFT-CRM-$Timestamp.zip"

New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
New-Item -ItemType Directory -Path $Stage -Force | Out-Null

try {
    $RobocopyArgs = @(
        $ProjectRoot, $Stage, '/E', '/R:2', '/W:2',
        '/XD', '.git', '.venv', 'venv', 'node_modules', '__pycache__', '.pytest_cache',
        'private_uploads', 'logs', 'backups', 'IOFT-CRM-Releases',
        '/XF', '.env', '.env.*', '*.pyc', '*.sqlite', '*.sqlite3', '*.backup', '*.dump',
        '*.log', '*.pre-*', '*.pem', '*.key', '*.p12', '*.pfx'
    )
    & robocopy.exe @RobocopyArgs | Out-Null
    $RoboCopyExitCode = $LASTEXITCODE
    if ($RoboCopyExitCode -ge 8) {
        throw "Release staging failed. Robocopy exit code: $RoboCopyExitCode"
    }

    # Copy the production build explicitly so it cannot be omitted by staging filters.
    $StagedFrontend = Join-Path $Stage 'frontend'
    $StagedFrontendDist = Join-Path $StagedFrontend 'dist'
    New-Item -ItemType Directory -Path $StagedFrontend -Force | Out-Null
    if (Test-Path -LiteralPath $StagedFrontendDist) {
        Remove-Item -LiteralPath $StagedFrontendDist -Recurse -Force
    }
    Copy-Item -LiteralPath $FrontendDist -Destination $StagedFrontendDist -Recurse -Force

    Copy-Item -LiteralPath $WebConfig -Destination (Join-Path $StagedFrontendDist 'web.config') -Force
    Copy-Item -LiteralPath $SafeTemplate -Destination (Join-Path $Stage 'deployment\windows\.env.production.example') -Force

    # Remove sensitive and transient files from the staged release.
    $ForbiddenPatterns = @('.env', '.env.*', '*.pre-*', '*.pyc', '*.sqlite*', '*.backup', '*.dump', '*.log', '*.pem', '*.key', '*.p12', '*.pfx')
    Get-ChildItem -LiteralPath $Stage -File -Recurse -Force | Where-Object {
        $File = $_
        $ApprovedTemplate = $File.FullName -eq (Join-Path $Stage 'deployment\windows\.env.production.example')
        $Forbidden = $false
        foreach ($Pattern in $ForbiddenPatterns) {
            if ($File.Name -like $Pattern) { $Forbidden = $true; break }
        }
        $Forbidden -and -not $ApprovedTemplate
    } | Remove-Item -Force

    $RequiredRelativeFiles = @(
        'frontend\dist\index.html',
        'frontend\dist\web.config',
        'backend\requirements.txt',
        'deployment\windows\PRODUCTION-DEPLOYMENT-RUNBOOK.md',
        'deployment\windows\.env.production.example'
    )
    foreach ($RelativePath in $RequiredRelativeFiles) {
        $Candidate = Join-Path $Stage $RelativePath
        if (-not (Test-Path -LiteralPath $Candidate -PathType Leaf)) {
            throw "Required staged release file is missing: $RelativePath"
        }
    }

    if (Test-Path -LiteralPath $Release) { Remove-Item -LiteralPath $Release -Force }
    Compress-Archive -Path (Join-Path $Stage '*') -DestinationPath $Release -CompressionLevel Optimal
    if (-not (Test-Path -LiteralPath $Release -PathType Leaf) -or (Get-Item -LiteralPath $Release).Length -le 0) {
        throw 'Release ZIP was not created or is empty.'
    }

    # Validate ZIP entries using normalized slash paths (ZIP entry names use forward slashes).
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $Archive = [System.IO.Compression.ZipFile]::OpenRead($Release)
    try {
        $EntryNames = @($Archive.Entries | ForEach-Object { $_.FullName.Replace('\', '/') })
        foreach ($RelativePath in $RequiredRelativeFiles) {
            $ZipPath = $RelativePath.Replace('\', '/')
            if ($EntryNames -notcontains $ZipPath) {
                throw "Release archive is missing required entry: $ZipPath"
            }
        }
        $UnsafeEntries = @($EntryNames | Where-Object {
            $_ -match '(^|/)(\.env(\..*)?|private_uploads|backups|logs|node_modules|\.git|\.venv)(/|$)' -and
            $_ -ne 'deployment/windows/.env.production.example'
        })
        if ($UnsafeEntries.Count -gt 0) {
            throw "Release archive contains prohibited content: $($UnsafeEntries -join ', ')"
        }
    }
    finally {
        $Archive.Dispose()
    }

    Write-Host ''
    Write-Host 'IOFT CRM RELEASE PACKAGE CREATED AND VALIDATED' -ForegroundColor Green
    Write-Host "Release: $Release"
    Write-Host "Size: $((Get-Item -LiteralPath $Release).Length) bytes"
    Write-Host 'Frontend production build and IIS web.config included.'
    Write-Host 'Required archive entries verified; sensitive runtime data excluded.'
}
finally {
    if (Test-Path -LiteralPath $Stage) {
        Remove-Item -LiteralPath $Stage -Recurse -Force -ErrorAction SilentlyContinue
    }
}
