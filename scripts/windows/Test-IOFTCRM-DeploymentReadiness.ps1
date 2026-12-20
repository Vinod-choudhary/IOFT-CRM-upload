[CmdletBinding()]
param(
    [string]$ProjectRoot = '',
    [string]$DataRoot = 'C:\IOFT-CRM\data'
)

$ErrorActionPreference = 'Stop'

# Resolve the project root after parameter binding. PSScriptRoot can be empty
# while PowerShell evaluates a parameter's default expression in some hosts.
if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $scriptPath = $PSCommandPath
    if ([string]::IsNullOrWhiteSpace($scriptPath)) {
        $scriptPath = $MyInvocation.MyCommand.Path
    }
    if ([string]::IsNullOrWhiteSpace($scriptPath)) {
        throw 'Unable to determine the script location. Pass -ProjectRoot with the CRM project directory.'
    }
    $ProjectRoot = (Resolve-Path -LiteralPath (Join-Path (Split-Path -Parent $scriptPath) '..\..')).Path
} else {
    $ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path
}

$results = [System.Collections.Generic.List[object]]::new()

function Add-Check([string]$Name, [bool]$Passed, [string]$Detail) {
    $script:results.Add([pscustomobject]@{ Check = $Name; Status = $(if ($Passed) { 'PASS' } else { 'REVIEW' }); Detail = $Detail })
}

$requiredPaths = @(
    'backend\app\main.py',
    'backend\alembic.ini',
    'backend\requirements.txt',
    'frontend\package.json',
    'deployment\windows\web.config',
    'deployment\windows\PRODUCTION-DEPLOYMENT-RUNBOOK.md',
    'scripts\windows\Backup-IOFTCRM.ps1',
    'scripts\windows\Restore-IOFTCRM-Database.ps1'
)
foreach ($relative in $requiredPaths) {
    $path = Join-Path $ProjectRoot $relative
    Add-Check "Required file: $relative" (Test-Path -LiteralPath $path -PathType Leaf) $(if (Test-Path -LiteralPath $path -PathType Leaf) { 'Present' } else { 'Missing' })
}

$envPath = Join-Path $ProjectRoot '.env'
$envExample = Join-Path $ProjectRoot 'deployment\windows\.env.production.example'
Add-Check 'Production environment template' (Test-Path -LiteralPath $envExample -PathType Leaf) $(if (Test-Path -LiteralPath $envExample -PathType Leaf) { 'Present' } else { 'Missing' })
if (Test-Path -LiteralPath $envPath -PathType Leaf) {
    $envText = Get-Content -LiteralPath $envPath -Raw
    foreach ($key in @('DATABASE_URL', 'SECRET_KEY', 'CORS_ORIGINS')) {
        $pattern = '(?m)^\s*' + [regex]::Escape($key) + '\s*=\s*(?!=\s*$).+'
        $present = [regex]::IsMatch($envText, $pattern)
        Add-Check "Local .env key: $key" $present $(if ($present) { 'Configured (value hidden)' } else { 'Missing or empty' })
    }
} else {
    Add-Check 'Local .env file' $false 'Not found; configure it only on the target server.'
}

foreach ($directory in @('profile_photos', 'crm_documents', 'trainer_documents', 'logs', 'backups')) {
    $path = Join-Path $DataRoot $directory
    $exists = Test-Path -LiteralPath $path -PathType Container
    Add-Check "Runtime data directory: $directory" $exists $(if ($exists) { 'Present' } else { 'Not created yet; create during server provisioning' })
}

$gitIgnore = Join-Path $ProjectRoot '.gitignore'
$ignoreText = if (Test-Path -LiteralPath $gitIgnore) { Get-Content -LiteralPath $gitIgnore -Raw } else { '' }
$secretIgnored = $ignoreText -match '(?m)^\.env\s*$' -or $ignoreText -match '(?m)^\.env\*'
Add-Check 'Git ignores environment files' $secretIgnored $(if ($secretIgnored) { 'Environment files are ignored' } else { 'Review .gitignore before pushing' })

$results | Format-Table -AutoSize -Wrap
$failed = @($results | Where-Object Status -eq 'REVIEW').Count
Write-Host "`nReadiness checks requiring review: $failed of $($results.Count)"
Write-Host 'Read-only check: no files, database records, services, permissions or environment values were changed.'
if ($failed -gt 0) { exit 2 }
exit 0
