<#
.SYNOPSIS  End-to-end test of both production webhooks through the self-hosted n8n (Caddy TLS, self-signed => -k).
           ingest test doc -> dedup -> grounded cited answer -> out-of-scope refusal -> delete test doc.
#>
[CmdletBinding()]
param([string]$N8nUrl = 'https://localhost:8443', [string]$RagUrl = 'http://localhost:8095', [int]$Retries = 12)
. "$PSScriptRoot\common.ps1"
Set-StrictMode -Off   # tolerate missing JSON fields; they are reported as FAIL instead
$pass = 0; $fail = 0
function Test-Check([string]$Name, [bool]$Ok, [string]$Detail) {
    if ($Ok) { $script:pass++; Write-Host "  [PASS] $Name ($Detail)" } else { $script:fail++; Write-Host "  [FAIL] $Name ($Detail)" }
}
$note = @{ filename = 'n8n-ps-test-note.md'; category = 'test'; text = "# PS Test Note`n`nThe PowerShell webhook test codeword for the river drill is HERON-2048." }
$WebhookBase = "$N8nUrl/webhook"; $MaxTries = [math]::Max(1, $Retries)
function Invoke-Webhook([string]$Path, $Body, [int]$TimeoutSec = 300) {
    # a freshly (re)published workflow can take ~30 s to register its webhook -> retry on 404
    for ($i = 1; $i -le $MaxTries; $i++) {
        $resp = Invoke-Http -Method POST -Url "$WebhookBase/$Path" -JsonBody $Body -Insecure -TimeoutSec $TimeoutSec
        if ($resp.Code -ne 404) { return $resp }
        Start-Sleep -Seconds 5
    }
    return $resp
}
$r = Invoke-Webhook "rag-ingest" $note 120
$docId = $null; if ($r.Json -and ($r.Json.PSObject.Properties.Name -contains 'doc_id')) { $docId = $r.Json.doc_id }
Test-Check 'rag-ingest: new doc -> ingested' ($r.Code -eq 200 -and $r.Json.status -eq 'ingested') "HTTP $($r.Code), $($r.Ms) ms"
$r = Invoke-Webhook "rag-ingest" $note 120
Test-Check 'rag-ingest: same doc -> skipped' ($r.Code -eq 200 -and $r.Json.status -eq 'skipped') "HTTP $($r.Code), $($r.Ms) ms"
$r = Invoke-Webhook "rag-chat" @{ question = 'What is the PowerShell webhook test codeword for the river drill?' }
$okCite = $false; if ($r.Json -and $r.Json.citations) { $okCite = [bool]($r.Json.citations | Where-Object { $_.filename -eq 'n8n-ps-test-note.md' }) }
Test-Check 'rag-chat: grounded answer with citation' ($r.Code -eq 200 -and $r.Json.status -eq 'answered' -and "$($r.Json.answer)" -match 'HERON-2048' -and $okCite) "HTTP $($r.Code), $($r.Ms) ms"
if ($r.Json) { Write-Host "         answer: $(("$($r.Json.answer)" -split "`n")[0])" }
$r = Invoke-Webhook "rag-chat" @{ question = 'What is the capital of France?' }
Test-Check 'rag-chat: out-of-scope -> refused, 0 citations' ($r.Code -eq 200 -and $r.Json.status -eq 'refused' -and @($r.Json.citations).Count -eq 0) "HTTP $($r.Code), $($r.Ms) ms"
if ($docId) {
    $d = Invoke-Http -Method DELETE -Url "$RagUrl/api/documents/$docId" -Headers (Get-RagAuthHeader)
    Test-Check 'cleanup: test doc deleted' ($d.Code -eq 200) "HTTP $($d.Code)"
}
Write-Host "`n== RESULT: $pass/$($pass + $fail) passed =="
if ($fail -gt 0) { exit 1 } else { exit 0 }
