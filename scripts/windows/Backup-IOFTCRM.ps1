[CmdletBinding()]
param(
    [string]$ProjectRoot = "C:\Users\DELL\Desktop\IOFT-CRM",
    [string]$DataRoot = "C:\IOFT-CRM\data",
    [string]$DatabaseHost = "127.0.0.1",
    [int]$DatabasePort = 5432,
    [string]$DatabaseName = "ioft_crm",
    [string]$DatabaseUser = "postgres",
    [int]$RetentionDays = 14
)

$ErrorActionPreference = "Stop"

$BackupRoot = Join-Path $DataRoot "backups"
$Timestamp = Get-Date -Format "yyyyMMdd-HHmmss"

$DatabaseBackup = Join-Path $BackupRoot "database-$Timestamp.dump"
$FilesBackup = Join-Path $BackupRoot "uploads-$Timestamp.zip"

$TempDatabaseBackup = "$DatabaseBackup.tmp"
$TempFilesBackup = Join-Path $BackupRoot "uploads-$Timestamp.tmp.zip"

New-Item -ItemType Directory -Path $BackupRoot -Force | Out-Null

try {
    $PgDump = Get-Command pg_dump.exe -ErrorAction Stop

    $env:PGCONNECT_TIMEOUT = "15"

    & $PgDump.Source `
        --host $DatabaseHost `
        --port $DatabasePort `
        --username $DatabaseUser `
        --dbname $DatabaseName `
        --format custom `
        --no-owner `
        --file $TempDatabaseBackup

    if ($LASTEXITCODE -ne 0) {
        throw "PostgreSQL backup failed."
    }

    if (-not (Test-Path $TempDatabaseBackup)) {
        throw "Database backup file was not created."
    }

    if ((Get-Item $TempDatabaseBackup).Length -le 0) {
        throw "Database backup file is empty."
    }

    Move-Item $TempDatabaseBackup $DatabaseBackup

    $SourceDirectories = @(
        (Join-Path $ProjectRoot "backend\private_uploads\profile_photos"),
        (Join-Path $ProjectRoot "backend\private_uploads\crm_documents"),
        (Join-Path $ProjectRoot "backend\private_uploads\trainer_documents"),
        (Join-Path $DataRoot "profile_photos"),
        (Join-Path $DataRoot "crm_documents"),
        (Join-Path $DataRoot "trainer_documents")
    )

    $TempStage = Join-Path $env:TEMP "IOFT-CRM-Backup-$Timestamp"

    New-Item -ItemType Directory -Path $TempStage -Force | Out-Null

    $CopiedCount = 0

    foreach ($Source in $SourceDirectories) {
        if (Test-Path $Source) {
            $FolderName = Split-Path $Source -Leaf
            $Destination = Join-Path $TempStage "$FolderName-$CopiedCount"

            Copy-Item $Source `
                -Destination $Destination `
                -Recurse `
                -Force

            $CopiedCount++
        }
    }

    if ($CopiedCount -gt 0) {
        Compress-Archive `
            -Path "$TempStage\*" `
            -DestinationPath $TempFilesBackup `
            -CompressionLevel Optimal `
            -Force

        if (-not (Test-Path $TempFilesBackup)) {
            throw "Upload archive was not created."
        }

        if ((Get-Item $TempFilesBackup).Length -le 0) {
            throw "Upload archive is empty."
        }

        Move-Item $TempFilesBackup $FilesBackup
    }

    Remove-Item $TempStage -Recurse -Force -ErrorAction SilentlyContinue

    $Cutoff = (Get-Date).AddDays(-$RetentionDays)

    Get-ChildItem $BackupRoot -File |
        Where-Object {
            $_.LastWriteTime -lt $Cutoff -and
            ($_.Name -like "database-*.dump" -or
             $_.Name -like "uploads-*.zip")
        } |
        Remove-Item -Force

    Write-Host "Database backup: $DatabaseBackup"

    if (Test-Path $FilesBackup) {
        Write-Host "Uploads backup: $FilesBackup"
    }

    Write-Host "Total storage directories included: $CopiedCount"
    Write-Host "Backup completed successfully."
}
catch {
    Remove-Item $TempDatabaseBackup -Force -ErrorAction SilentlyContinue
    Remove-Item $TempFilesBackup -Force -ErrorAction SilentlyContinue

    throw "IOFT CRM backup failed: $($_.Exception.Message)"
}
finally {
    Remove-Item Env:\PGCONNECT_TIMEOUT -ErrorAction SilentlyContinue
}