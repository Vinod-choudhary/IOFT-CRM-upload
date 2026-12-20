[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$BackupFile,

    [string]$DatabaseHost = "127.0.0.1",
    [int]$DatabasePort = 5432,
    [string]$DatabaseName = "ioft_crm",
    [string]$DatabaseUser = "postgres"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $BackupFile -PathType Leaf)) {
    throw "Backup file not found: $BackupFile"
}

$BackupFile = (Resolve-Path $BackupFile).Path

if ((Get-Item $BackupFile).Length -le 0) {
    throw "Backup file is empty."
}

$PgRestore = Get-Command pg_restore.exe -ErrorAction Stop
$PgRestoreList = Get-Command pg_restore.exe -ErrorAction Stop

Write-Host "======================================"
Write-Host "IOFT CRM DATABASE RESTORE"
Write-Host "======================================"
Write-Host "Backup: $BackupFile"
Write-Host "Database: $DatabaseName"
Write-Host "Host: $DatabaseHost"
Write-Host "User: $DatabaseUser"
Write-Host ""

Write-Warning "Restoration can modify existing database contents."
Write-Warning "Use an approved empty recovery database."
Write-Warning "Do not restore over production without authorization."

$Confirmation = Read-Host "Type RESTORE to continue"

if ($Confirmation -cne "RESTORE") {
    Write-Host "Restore cancelled."
    exit 0
}

& $PgRestoreList.Source --list $BackupFile | Out-Null

if ($LASTEXITCODE -ne 0) {
    throw "Backup archive validation failed."
}

& $PgRestore.Source `
    --host $DatabaseHost `
    --port $DatabasePort `
    --username $DatabaseUser `
    --dbname $DatabaseName `
    --no-owner `
    --exit-on-error `
    $BackupFile

if ($LASTEXITCODE -ne 0) {
    throw "Database restore failed with exit code $LASTEXITCODE."
}

Write-Host ""
Write-Host "Database restore command completed successfully."