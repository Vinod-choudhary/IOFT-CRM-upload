[CmdletBinding()]
param(
    [string]$ProjectRoot = "C:\IOFT-CRM\app",
    [string]$TaskName = "IOFT-CRM-Backend"
)

$ErrorActionPreference = "Stop"

$Runner = Join-Path $ProjectRoot "scripts\windows\Run-IOFTCRM-Backend.ps1"

if (-not (Test-Path $Runner)) {
    throw "Backend startup script not found: $Runner"
}

$PowerShell = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"

$Action = New-ScheduledTaskAction `
    -Execute $PowerShell `
    -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$Runner`"" `
    -WorkingDirectory $ProjectRoot

$Trigger = New-ScheduledTaskTrigger -AtStartup

$Principal = New-ScheduledTaskPrincipal `
    -UserId "SYSTEM" `
    -LogonType ServiceAccount `
    -RunLevel Highest

$Settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Principal $Principal `
    -Settings $Settings `
    -Description "Starts and maintains the IOFT CRM FastAPI backend." `
    -Force | Out-Null

Write-Host "Task registration script completed."
Write-Host "Task name: $TaskName"
Write-Host "Run this script as Administrator on the production server."
