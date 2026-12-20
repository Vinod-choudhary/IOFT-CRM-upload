[CmdletBinding()]
param(
    [string]$BackendUrl = "http://127.0.0.1:8000",
    [string]$FrontendUrl = "",
    [int]$TimeoutSeconds = 15
)

$ErrorActionPreference = "Stop"
$BackendUrl = $BackendUrl.TrimEnd('/')
$results = [System.Collections.Generic.List[object]]::new()

function Add-Result {
    param([string]$Check, [string]$Status, [string]$Detail)
    $results.Add([pscustomobject]@{ Check = $Check; Status = $Status; Detail = $Detail })
}

try {
    $health = Invoke-RestMethod -Uri "$BackendUrl/health" -Method Get -TimeoutSec $TimeoutSeconds
    if ($health.status -eq "healthy" -and $health.database -eq "connected") {
        Add-Result "Backend and PostgreSQL readiness" "PASS" "Healthy; database connected; version $($health.version)"
    }
    else {
        Add-Result "Backend and PostgreSQL readiness" "FAIL" "Unexpected health response: status=$($health.status), database=$($health.database)"
    }
}
catch {
    Add-Result "Backend and PostgreSQL readiness" "FAIL" $_.Exception.Message
}

if ($FrontendUrl) {
    try {
        $response = Invoke-WebRequest -Uri $FrontendUrl -Method Get -TimeoutSec $TimeoutSeconds -UseBasicParsing
        if ([int]$response.StatusCode -ge 200 -and [int]$response.StatusCode -lt 400) {
            Add-Result "Frontend HTTP response" "PASS" "HTTP $($response.StatusCode)"
        }
        else {
            Add-Result "Frontend HTTP response" "FAIL" "HTTP $($response.StatusCode)"
        }
    }
    catch {
        Add-Result "Frontend HTTP response" "FAIL" $_.Exception.Message
    }
}
else {
    Add-Result "Frontend HTTP response" "SKIP" "Pass -FrontendUrl to check the deployed frontend."
}

$results | Format-Table -AutoSize -Wrap
$failed = @($results | Where-Object { $_.Status -eq "FAIL" }).Count
if ($failed -gt 0) {
    Write-Error "$failed deployment smoke check(s) failed."
    exit 2
}
Write-Host "Deployment smoke checks completed. Review any SKIP entries above." -ForegroundColor Green
exit 0
