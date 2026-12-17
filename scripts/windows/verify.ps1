<#
.SYNOPSIS  Live verification of the RAG stack from PowerShell (Windows PowerShell 5.1 / PowerShell 7+).
           PowerShell port of the core checks in scripts/verify.sh. Prints X/Y passed; exit code 1 if any check fails.
.EXAMPLE   .\scripts\windows\verify.ps1
#>
[CmdletBinding()]
param([string]$RagUrl = 'http://localhost:8095', [switch]$SkipLlm)
. "$PSScriptRoot\common.ps1"
Set-StrictMode -Off   # tolerate missing JSON fields; they are reported as FAIL instead
$ErrorActionPreference = 'Continue'
$qPort = Get-DotEnvValue 'QDRANT_HTTP_PORT'; if (-not $qPort) { $qPort = '6333' }
$QUrl = "http://localhost:$qPort"
$QKey = Get-DotEnvValue 'QDRANT_API_KEY'
$QH = @{ 'api-key' = $QKey }
$AH = Get-RagAuthHeader
$script:Pass = 0; $script:Fail = 0
$t0 = Get-Date
function Check([string]$Name, [bool]$Ok, [string]$Got = '') {
    if ($Ok) { $script:Pass++; Write-Host "  [PASS] $Name" } else { $script:Fail++; Write-Host "  [FAIL] $Name (got: $Got)" }
}
function Has($obj, [string]$prop) { return ($null -ne $obj) -and ($obj.PSObject.Properties.Name -contains $prop) }
function Get-VectorCount { $r = Invoke-Http -Method POST -Url "$QUrl/collections/rag_docs/points/count" -Headers $QH -JsonBody '{"exact":true}'; if ($r.Json) { return [int]$r.Json.result.count } else { return -1 } }
function Post([string]$Path, $Body) { return Invoke-Http -Method POST -Url "$RagUrl$Path" -Headers $AH -JsonBody $Body }
Write-Host ("== RAG Knowledge-Base Chatbot - PowerShell verification {0:yyyy-MM-dd HH:mm:ss} (PowerShell {1} {2}) ==" -f (Get-Date), $PSVersionTable.PSVersion, $PSVersionTable.PSEdition)

Write-Step '1. Containers & isolation'
foreach ($c in 'rag-qdrant', 'rag-ollama', 'rag-app') { $s = Get-ContainerState $c; Check "$c running & healthy" ($s -eq 'running/healthy') $s }
$net = "$(Invoke-Docker network inspect rag-chatbot_rag_internal_net -f '{{.Internal}}' 2>$null)".Trim()
Check 'rag_internal_net is internal (no internet)' ($net -eq 'true') $net
$ro = "$(Invoke-Docker inspect -f '{{.HostConfig.ReadonlyRootfs}} {{.Config.User}}' rag-app 2>$null)".Trim()
Check 'rag-app read-only rootfs + non-root user 10001' ($ro -eq 'true 10001') $ro
$ports = "$(Invoke-Docker port rag-app 2>$null)"
Check 'rag-app published on 127.0.0.1 only' ($ports -match '127\.0\.0\.1:' -and $ports -notmatch '0\.0\.0\.0:') $ports

Write-Step '2. Health & UI'
$h = Invoke-Http -Url "$RagUrl/api/health"
Check '/api/health status=ok, both models ready' ($h.Code -eq 200 -and $h.Json.status -eq 'ok' -and $h.Json.models_ready) $h.Body
if ($h.Json) { Write-Host ("   versions: app={0} qdrant={1} ollama={2} models={3}" -f $h.Json.app, $h.Json.qdrant, $h.Json.ollama, ($h.Json.ollama_models -join ',')) }
$ui = Invoke-Http -Url "$RagUrl/"
Check 'Web UI / returns 200 with app title' ($ui.Code -eq 200 -and $ui.Body -match 'RAG Knowledge-Base Chatbot') $ui.Code
Check 'Web UI <script> block is closed (UI JavaScript can run)' ($ui.Body -match '<\/script></body>' -and $ui.Body -notmatch '<\\/script>') ''
$hd = Invoke-Http -Url "$RagUrl/" -HeadOnly
Check 'security headers (nosniff, X-Frame-Options DENY)' ($hd.Body -match '(?im)^x-content-type-options:\s*nosniff' -and $hd.Body -match '(?im)^x-frame-options:\s*deny') ''
foreach ($p in '/api/documents', '/api/stats') { $r = Invoke-Http -Url "$RagUrl$p" -Headers $AH; Check "$p 200" ($r.Code -eq 200) $r.Code }

Write-Step '3. Qdrant collection'
$col = Invoke-Http -Url "$QUrl/collections/rag_docs" -Headers $QH
$okCol = $false; if ($col.Json) { $v = $col.Json.result.config.params.vectors; $okCol = ($col.Json.result.status -eq 'green' -and $v.size -eq 768 -and $v.distance -eq 'Cosine') }
Check 'collection green, 768-dim, Cosine' $okCol $col.Code
$na = Invoke-Http -Url "$QUrl/collections"
Check 'Qdrant rejects requests without API key (401)' ($na.Code -eq 401) $na.Code

Write-Step '4. Ingestion and SHA-256 dedup'
$docs = (Invoke-Http -Url "$RagUrl/api/documents" -Headers $AH).Json
$vc = Get-VectorCount
Check "6 sample docs indexed ($($docs.total_documents) docs, $($docs.total_chunks) chunks)" ($docs.total_documents -eq 6) $docs.total_documents
Check "Qdrant vector count ($vc) == document chunks ($($docs.total_chunks))" ($vc -eq $docs.total_chunks) $vc
Check 'PDF ingested (quarterly-ops-brief.pdf, chunks > 0)' ([bool]($docs.documents | Where-Object { $_.source -eq 'quarterly-ops-brief.pdf' -and $_.chunks -gt 0 })) ''
$ing = & (Join-Path $PSScriptRoot 'ingest-samples.ps1') -RagUrl $RagUrl 6>&1 | Out-String
$skipped = ([regex]::Matches($ing, '(?m)^skipped')).Count
Check 're-uploading all 6 sample files -> 6x skipped (unchanged)' ($skipped -eq 6) "$skipped skipped"
Check 'zero duplicate vectors after re-upload' ((Get-VectorCount) -eq $vc) ''
$note = @{ filename = 'verify-ps-temp-note.md'; category = 'test'; text = "# Verify Note`n`nThe PowerShell verification passphrase for the lighthouse drill is ORCHID-7731." }
$r = Post '/api/ingest-text' $note
Check '/api/ingest-text new doc -> ingested' ($r.Json.status -eq 'ingested') $r.Body
$tid = $null; if (Has $r.Json 'doc_id') { $tid = $r.Json.doc_id }
$r = Post '/api/ingest-text' $note
Check 'same text again -> skipped (SHA-256 unchanged)' ($r.Json.status -eq 'skipped') $r.Body
$note.text = $note.text -replace 'ORCHID-7731', 'TULIP-4410'
$r = Post '/api/ingest-text' $note
Check 'changed content, same filename -> updated' ($r.Json.status -eq 'updated') $r.Body
if ($tid) { $d = Invoke-Http -Method DELETE -Url "$RagUrl/api/documents/$tid" -Headers $AH; Check 'DELETE /api/documents/{id} removes temp doc' ($d.Code -eq 200 -and $d.Json.chunks_removed -ge 1) $d.Body }
Check 'vector count back to baseline' ((Get-VectorCount) -eq $vc) ''

Write-Step '5. Upload security'
$tmpOk = Join-Path ([System.IO.Path]::GetTempPath()) 'rag-ok.md'
[System.IO.File]::WriteAllText($tmpOk, "# hi`n`nsafe text`n")
$tests = @(
    @('path traversal filename ../../etc/passwd.md rejected (400)', "file=@$tmpOk;filename=../../etc/passwd.md", 400),
    @('.exe extension rejected (415)', "file=@$tmpOk;filename=payload.exe", 415),
    @('fake PDF (bad magic bytes) rejected (400)', "file=@$tmpOk;filename=fake.pdf", 400)
)
foreach ($t in $tests) { $r = Invoke-Http -Method POST -Url "$RagUrl/api/upload" -Headers $AH -Form @($t[1]); Check $t[0] ($r.Code -eq $t[2]) $r.Code }
$big = Join-Path ([System.IO.Path]::GetTempPath()) 'rag-big.txt'
$bytes = New-Object byte[] 6291456; for ($i = 0; $i -lt $bytes.Length; $i++) { $bytes[$i] = 97 }
[System.IO.File]::WriteAllBytes($big, $bytes)
$r = Invoke-Http -Method POST -Url "$RagUrl/api/upload" -Headers $AH -Form @("file=@$big;filename=big.txt")
Check '6 MB payload rejected (413, limit 5 MB)' ($r.Code -eq 413) $r.Code
Remove-Item $big, $tmpOk -Force -ErrorAction SilentlyContinue
Check 'no rejected file leaked into the index' ((Invoke-Http -Url "$RagUrl/api/documents" -Headers $AH).Json.total_documents -eq 6) ''

Write-Step '6. Retrieval'
$r = Post '/api/retrieve' @{ question = 'How many PTO days do employees earn per year?'; mode = 'hybrid'; top_k = 4 }
$res = @(); if ($r.Json -and $r.Json.results) { $res = @($r.Json.results) }
$top = ''; if ($res.Count -gt 0) { $top = $res[0].filename }
Check 'hybrid: top-1 = company-hr-leave-policy.md, 4 results' ($top -eq 'company-hr-leave-policy.md' -and $res.Count -eq 4) $r.Code

if (-not $SkipLlm) {
    Write-Step '7. Grounded chat with citations (live LLM)'
    $r = Post '/api/chat' @{ question = 'How many PTO days do regular employees earn per year?'; mode = 'hybrid'; top_k = 4 }
    if ($r.Json) { Write-Host "   answer: $("$($r.Json.answer)".Substring(0, [math]::Min(160, "$($r.Json.answer)".Length)))  ($([math]::Round($r.Ms / 1000, 2)) s)" }
    Check 'grounded=true, refused=false' ($r.Json.grounded -and -not $r.Json.refused) $r.Body
    Check 'answer contains the fact (18 days) and a [n] citation' ("$($r.Json.answer)" -match '18' -and "$($r.Json.answer)" -match '\[\d\]') ''
    $nSrc = @($r.Json.sources).Count
    Check 'every citation maps to a retrieved chunk, 0 invalid' (@($r.Json.citations).Count -ge 1 -and $r.Json.citation_check.invalid_removed -eq 0 -and -not ($r.Json.citations | Where-Object { $_.index -lt 1 -or $_.index -gt $nSrc })) ''
    Check 'citation -> company-hr-leave-policy.md' ([bool]($r.Json.citations | Where-Object { $_.filename -eq 'company-hr-leave-policy.md' -and $_.score -gt 0 })) ''
}
Write-Step '8. Out-of-scope refusal guardrail'
$r = Post '/api/chat' @{ question = 'What is the capital of France?' }
Check 'out-of-scope -> refused, not grounded, 0 citations' ($r.Json.refused -and -not $r.Json.grounded -and @($r.Json.citations).Count -eq 0) $r.Body
Check 'deterministic refusal (below min_score, LLM not called)' ($r.Json.refusal_reason -eq 'below_min_score' -and $r.Json.timings.llm_ms -eq 0) ''
$r = Post '/api/chat' '{"question":"","mode":"hybrid"}'
Check 'empty question rejected (422)' ($r.Code -eq 422) $r.Code

Write-Step '9. n8n workflow files'
foreach ($w in 'rag-chat-n8n-workflow.json', 'rag-ingest-n8n-workflow.json') {
    $ok = $true; try { $null = Get-Content -Raw (Join-Path (Join-Path $script:ProjectRoot 'workflows') $w) | ConvertFrom-Json } catch { $ok = $false }
    Check "$w valid JSON" $ok ''
}
$total = $script:Pass + $script:Fail
Write-Host ("`n== RESULT: {0}/{1} passed, {2} failed ({3:N0} s) ==" -f $script:Pass, $total, $script:Fail, ((Get-Date) - $t0).TotalSeconds)
if ($script:Fail -gt 0) { exit 1 } else { exit 0 }
