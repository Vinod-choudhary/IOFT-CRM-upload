[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$ServiceAccount,

    [string]$DataRoot = "C:\IOFT-CRM\data"
)

$ErrorActionPreference = "Stop"
$directories = @(
    (Join-Path $DataRoot "profile_photos"),
    (Join-Path $DataRoot "crm_documents"),
    (Join-Path $DataRoot "trainer_documents"),
    (Join-Path $DataRoot "logs"),
    (Join-Path $DataRoot "backups")
)

foreach ($directory in $directories) {
    New-Item -ItemType Directory -Path $directory -Force | Out-Null
    & icacls.exe $directory /inheritance:r `
        /grant:r "${ServiceAccount}:(OI)(CI)M" `
        "SYSTEM:(OI)(CI)F" `
        "BUILTIN\Administrators:(OI)(CI)F" | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to apply permissions to $directory (icacls exit $LASTEXITCODE)."
    }
    Write-Host "Prepared private directory: $directory"
}

Write-Host "Directory preparation complete. The application service account has Modify access."
