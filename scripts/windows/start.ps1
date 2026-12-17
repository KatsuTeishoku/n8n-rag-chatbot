<#
.SYNOPSIS  Starts the RAG stack (docker compose up), waits until all containers are healthy and checks both models.
.EXAMPLE   .\scripts\windows\start.ps1                 # first run builds rag-app and pulls ~2.2 GB of models
.EXAMPLE   .\scripts\windows\start.ps1 -Gpu            # NVIDIA GPU override (docker-compose.gpu.yml, untested)
#>
[CmdletBinding()]
param([switch]$Gpu, [switch]$NoBuild, [int]$TimeoutSec = 900)
. "$PSScriptRoot\common.ps1"
Set-Location $script:ProjectRoot
if (-not (Test-Path '.env')) { Write-Error '.env not found. Run .\scripts\windows\setup.ps1 first.' }

$files = @('-f', 'docker-compose.yml'); if ($Gpu) { $files += @('-f', 'docker-compose.gpu.yml') }
$up = @('compose') + $files + @('up', '-d'); if (-not $NoBuild) { $up += '--build' }
Write-Step ("docker " + ($up -join ' '))
Invoke-Docker @up
if ($LASTEXITCODE -ne 0) { Write-Error "docker compose up failed (exit $LASTEXITCODE). Is Docker Desktop running? Port in use? See docs/TROUBLESHOOTING.md" }

Write-Step 'Waiting for healthy containers'
$deadline = (Get-Date).AddSeconds($TimeoutSec)
$names = @('rag-qdrant', 'rag-ollama', 'rag-app')
do {
    $states = $names | ForEach-Object { "$_=$(Get-ContainerState $_)" }
    $allOk = -not ($states | Where-Object { $_ -notlike '*=running/healthy' })
    Write-Host ("  {0:HH:mm:ss}  {1}" -f (Get-Date), ($states -join '  '))
    if (-not $allOk) { Start-Sleep -Seconds 5 }
} while (-not $allOk -and (Get-Date) -lt $deadline)
if (-not $allOk) { Write-Error "Containers not healthy after $TimeoutSec s. Check: docker compose logs --tail 50" }

Write-Step 'Models (rag-ollama-init pulls nomic-embed-text + qwen2.5:3b on first start)'
$appPort = Get-DotEnvValue 'APP_PORT'; if (-not $appPort) { $appPort = '8095' }
do {
    $h = Invoke-Http -Url "http://localhost:$appPort/api/health" -TimeoutSec 10
    $ready = ($h.Code -eq 200 -and $h.Json -and $h.Json.models_ready)
    if (-not $ready) {
        $models = ''; if ($h.Json) { $models = ($h.Json.ollama_models -join ', ') }
        Write-Host ("  {0:HH:mm:ss}  models ready: no (present: {1}) - pulling... (docker logs -f rag-ollama-init)" -f (Get-Date), $models)
        Start-Sleep -Seconds 10
    }
} while (-not $ready -and (Get-Date) -lt $deadline)
if (-not $ready) { Write-Error 'Models not ready in time. Run: docker logs rag-ollama-init   (or docker exec rag-ollama ollama pull qwen2.5:3b)' }
Write-Host ("  status={0} app={1} qdrant={2} ollama={3} models={4}" -f $h.Json.status, $h.Json.app, $h.Json.qdrant, $h.Json.ollama, ($h.Json.ollama_models -join ', '))
Write-Host "`nRAG stack is up: http://localhost:$appPort   Next: .\scripts\windows\ingest-samples.ps1 then .\scripts\windows\verify.ps1"
exit 0
