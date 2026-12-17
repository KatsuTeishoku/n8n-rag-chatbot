<#
.SYNOPSIS  Uploads the 6 sample documents through /api/upload. Idempotent: unchanged files are reported as "skipped".
.EXAMPLE   .\scripts\windows\ingest-samples.ps1
.EXAMPLE   .\scripts\windows\ingest-samples.ps1 -Folder C:\Users\me\Documents\kb -Category personal   # your own .md/.txt/.pdf
#>
[CmdletBinding()]
param([string]$Folder = '', [string]$Category = 'general', [string]$RagUrl = 'http://localhost:8095')
. "$PSScriptRoot\common.ps1"
$map = [ordered]@{
    'company-hr-leave-policy.md' = 'hr'; 'it-security-incident-runbook.md' = 'it-security'; 'engineering-onboarding-guide.md' = 'engineering'
    'product-api-pricing-faq.md' = 'product'; 'n8n-automation-standards.md' = 'automation'; 'quarterly-ops-brief.pdf' = 'operations'
}
$files = @()
if ($Folder) {
    $files = Get-ChildItem -Path $Folder -File | Where-Object { $_.Extension -in '.md', '.txt', '.pdf' } | ForEach-Object { @{ Path = $_.FullName; Cat = $Category } }
} else {
    $sd = Join-Path $script:ProjectRoot 'sample-docs'
    $files = $map.Keys | ForEach-Object { @{ Path = (Join-Path $sd $_); Cat = $map[$_] } }
}
$counts = @{ ingested = 0; updated = 0; skipped = 0; error = 0 }
foreach ($f in $files) {
    $r = Invoke-Http -Method POST -Url "$RagUrl/api/upload" -Headers (Get-RagAuthHeader) -Form @("file=@$($f.Path)", "category=$($f.Cat)") -TimeoutSec 600
    $st = 'error'; $detail = $r.Body
    if ($r.Json -and ($r.Json.PSObject.Properties.Name -contains 'status')) { $st = $r.Json.status; $detail = "chunks=$($r.Json.chunks) ms=$($r.Json.ms)" }
    if (-not $counts.ContainsKey($st)) { $st = 'error' }
    $counts[$st]++
    Write-Host ("{0,-9} {1,-34} HTTP {2} {3}" -f $st, (Split-Path $f.Path -Leaf), $r.Code, $detail)
}
Write-Host ("`nSummary: {0} ingested, {1} updated, {2} skipped (unchanged), {3} errors" -f $counts.ingested, $counts.updated, $counts.skipped, $counts.error)
if ($counts.error -gt 0) { exit 1 } else { exit 0 }
