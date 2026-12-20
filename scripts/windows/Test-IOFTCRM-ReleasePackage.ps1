[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$ReleaseZip
)

$ErrorActionPreference = 'Stop'

$resolvedZip = (Resolve-Path -LiteralPath $ReleaseZip -ErrorAction Stop).Path
if (-not (Test-Path -LiteralPath $resolvedZip -PathType Leaf)) {
    throw "Release ZIP not found: $ReleaseZip"
}

Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [System.IO.Compression.ZipFile]::OpenRead($resolvedZip)
try {
    $names = @($archive.Entries | ForEach-Object {
        $_.FullName.Replace('\', '/').TrimStart('./')
    } | Where-Object { $_ })

    $required = @(
        'frontend/dist/index.html',
        'frontend/dist/web.config',
        'backend/app/main.py',
        'backend/requirements.txt',
        'deployment/windows/PRODUCTION-DEPLOYMENT-RUNBOOK.md',
        'deployment/windows/.env.production.example'
    )

    $results = [System.Collections.Generic.List[object]]::new()
    foreach ($item in $required) {
        $found = $names -contains $item
        $results.Add([pscustomobject]@{
            Check = "Required release file: $item"
            Status = if ($found) { 'PASS' } else { 'FAIL' }
            Detail = if ($found) { 'Present' } else { 'Missing' }
        })
    }

    $forbidden = @(
        '(^|/).env$',
        '(^|/).env\.(?!production\.example$)',
        '(^|/)(\.git|node_modules|\.venv|venv|private_uploads|backups|logs)(/|$)',
        '\.(pem|key|p12|pfx|sqlite|sqlite3|dump|backup)$',
        '\.pre-[^/]+$'
    )
    $unsafe = @($names | Where-Object {
        $entry = $_
        foreach ($pattern in $forbidden) {
            if ($entry -match $pattern) { return $true }
        }
        return $false
    })

    $results.Add([pscustomobject]@{
        Check = 'Sensitive and temporary files excluded'
        Status = if ($unsafe.Count -eq 0) { 'PASS' } else { 'FAIL' }
        Detail = if ($unsafe.Count -eq 0) { 'No prohibited entries found' } else { ($unsafe -join '; ') }
    })

    $results | Format-Table -AutoSize -Wrap
    $failed = @($results | Where-Object Status -eq 'FAIL').Count
    Write-Host "`nRelease package checks: $($results.Count - $failed) passed; $failed failed."
    if ($failed -gt 0) { exit 2 }
}
finally {
    $archive.Dispose()
}
