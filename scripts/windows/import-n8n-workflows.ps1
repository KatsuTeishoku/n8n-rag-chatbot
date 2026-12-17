<#
.SYNOPSIS  Imports both RAG workflows into the self-hosted n8n container with the n8n CLI and publishes (activates) them.
           Re-running is safe: the fixed workflow IDs are overwritten, other workflows are not touched.
.NOTES     Equivalent UI path: n8n editor (https://localhost:8443) > Workflows > Import from File > Publish/Activate.
#>
[CmdletBinding()]
param([string]$N8nContainer = 'n8n', [switch]$NoPublish)
. "$PSScriptRoot\common.ps1"
$wf = @(
    @{ File = 'rag-ingest-n8n-workflow.json'; Id = 'ragkbingest00002' },
    @{ File = 'rag-chat-n8n-workflow.json'; Id = 'ragkbchat0000002' }
)
foreach ($w in $wf) {
    $src = Join-Path (Join-Path $script:ProjectRoot 'workflows') $w.File
    Invoke-Docker cp $src "$($N8nContainer):/tmp/$($w.File)" | Out-Null
    if ($LASTEXITCODE -ne 0) { Write-Error "docker cp failed for $($w.File)" }
    $o = Invoke-Docker exec $N8nContainer n8n import:workflow "--input=/tmp/$($w.File)" 2>&1 | Out-String
    if ($o -notmatch 'Successfully imported') { Write-Error "Import failed for $($w.File): $o" }
    Write-Host "[OK] imported $($w.File) (id $($w.Id))"
    if (-not $NoPublish) {
        $p = Invoke-Docker exec $N8nContainer n8n publish:workflow "--id=$($w.Id)" 2>&1 | Out-String
        if ($p -notmatch 'Publishing workflow') { Write-Error "Publish failed for $($w.Id): $p" }
        Write-Host "[OK] published $($w.Id)"
    }
}
Write-Host 'Done. A running n8n picks up published workflows within ~30 s (otherwise: docker restart n8n). Test: .\scripts\windows\test-n8n-webhooks.ps1'
exit 0
