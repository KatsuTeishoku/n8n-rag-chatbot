<#
.SYNOPSIS  Stops the RAG stack. Default keeps containers + data; -Down removes containers (keeps volumes);
           -Purge also deletes the Qdrant index and downloaded models (asks for confirmation).
#>
[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'High')]
param([switch]$Down, [switch]$Purge)
. "$PSScriptRoot\common.ps1"
Set-Location $script:ProjectRoot
if ($Purge) {
    if ($PSCmdlet.ShouldProcess('rag-chatbot volumes (qdrant_storage, ollama_models)', 'docker compose down -v')) { Invoke-Docker compose down -v }
} elseif ($Down) { Invoke-Docker compose down }
else { Invoke-Docker compose stop }
if ($LASTEXITCODE -ne 0) { Write-Error "docker compose failed (exit $LASTEXITCODE)" }
Write-Host 'RAG stack stopped. Start again with .\scripts\windows\start.ps1'
exit 0
