[CmdletBinding()]
param(
    [string]$ProjectRoot = "C:\IOFT-CRM\app",
    [string]$TaskName = "IOFT-CRM-Daily-Backup"
)

$ErrorActionPreference = "Stop"

$BackupScript = Join-Path $ProjectRoot "scripts\windows\Backup-IOFTCRM.ps1"

if (-not (Test-Path $BackupScript)) {
    throw "Backup script not found: $BackupScript"
}

$PowerShell = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"

$Action = New-ScheduledTaskAction `
    -Execute $PowerShell `
    -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$BackupScript`"" `
    -WorkingDirectory $ProjectRoot

$Trigger = New-ScheduledTaskTrigger -Daily -At "2:00AM"

$Principal = New-ScheduledTaskPrincipal `
    -UserId "SYSTEM" `
    -LogonType ServiceAccount `
    -RunLevel Highest

$Settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) `
    -MultipleInstances IgnoreNew

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Principal $Principal `
    -Settings $Settings `
    -Description "Daily IOFT CRM PostgreSQL and uploaded-document backup." `
    -Force | Out-Null

Write-Host "Daily backup registration script created."
Write-Host "Schedule: Every day at 2:00 AM."
Write-Host "Task: $TaskName"
