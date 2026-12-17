<#
.SYNOPSIS  Lets the self-hosted n8n (Project 1, container "n8n") reach rag-app at http://rag-app:8095.
           Joins the n8n container to the RAG compose network (idempotent) and tests the connection from inside n8n.
.NOTES     The join is lost when the n8n container is re-created (docker compose up after an n8n update): just re-run this script.
           Alternative without joining networks: in both HTTP Request nodes use http://host.docker.internal:8095 (Docker Desktop
           resolves host.docker.internal to the Windows host; rag-app publishes 127.0.0.1:8095 there).
#>
[CmdletBinding()]
param([string]$N8nContainer = 'n8n', [string]$Network = 'rag-chatbot_rag_internal_net', [switch]$Disconnect)
. "$PSScriptRoot\common.ps1"
if ((Get-ContainerState $N8nContainer) -eq 'missing') { Write-Error "Container '$N8nContainer' not found. Start the self-hosted n8n stack (Project 1) first." }
$nets = (Invoke-Docker inspect -f '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}' $N8nContainer).Trim() -split '\s+'
if ($Disconnect) {
    if ($nets -contains $Network) { Invoke-Docker network disconnect $Network $N8nContainer; Write-Host "Disconnected $N8nContainer from $Network" } else { Write-Host 'Not connected - nothing to do' }
    exit 0
}
if ($nets -contains $Network) { Write-Host "$N8nContainer is already on $Network (no change)" }
else {
    Invoke-Docker network connect $Network $N8nContainer
    if ($LASTEXITCODE -ne 0) { Write-Error "docker network connect failed. Is the RAG stack running (network $Network)?" }
    Write-Host "Connected $N8nContainer to $Network"
}
$out = Invoke-Docker exec $N8nContainer wget -qO- -T 10 http://rag-app:8095/api/health 2>&1 | Out-String
if ($LASTEXITCODE -eq 0 -and $out -match '"status":"ok"') { Write-Host "[PASS] n8n -> http://rag-app:8095/api/health : $($out.Trim().Substring(0, [math]::Min(120, $out.Trim().Length)))..."; exit 0 }
Write-Host "[FAIL] n8n cannot reach rag-app: $out"
Write-Host 'Fallback: set both HTTP Request node URLs to http://host.docker.internal:8095/...'
exit 1
