# Shared helpers for the Windows PowerShell scripts (Windows PowerShell 5.1 and PowerShell 7+).
# Dot-sourced by the other scripts:  . "$PSScriptRoot\common.ps1"
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

$script:ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$script:RunningOnWindows = ($env:OS -eq 'Windows_NT')
# curl.exe ships with Windows 10 1803+ / Windows 11. "curl" alone is an alias of Invoke-WebRequest in PS 5.1.
if (Get-Command 'curl.exe' -CommandType Application -ErrorAction SilentlyContinue) { $script:Curl = 'curl.exe' } else { $script:Curl = 'curl' }

function Invoke-Docker {
    # RAG_DOCKER_SUDO=1 is only for Linux hosts where docker needs sudo (not needed with Docker Desktop).
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$DockerArgs)
    if ($env:RAG_DOCKER_SUDO -eq '1') { & sudo docker @DockerArgs } else { & docker @DockerArgs }
}

function Get-DotEnvValue {
    param([string]$Name, [string]$Path = (Join-Path $script:ProjectRoot '.env'))
    if (-not (Test-Path $Path)) { return '' }
    foreach ($line in Get-Content -Path $Path) {
        if ($line -match "^\s*$([regex]::Escape($Name))=(.*)$") { return $Matches[1].Trim() }
    }
    return ''
}

function Get-RandomHex {
    param([int]$Bytes = 32)
    $buf = New-Object byte[] $Bytes
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($buf); $rng.Dispose()
    return (($buf | ForEach-Object { $_.ToString('x2') }) -join '')
}

function Invoke-Http {
    # Uniform HTTP helper built on curl.exe so it behaves the same in PS 5.1 and PS 7.
    # Returns [pscustomobject]@{ Code; Body; Json; Ms }. JSON bodies go through a temp file (no quoting issues).
    param(
        [string]$Method = 'GET', [string]$Url, $JsonBody = $null, [string[]]$Form = @(),
        [hashtable]$Headers = @{}, [int]$TimeoutSec = 300, [switch]$Insecure, [switch]$HeadOnly
    )
    $bodyFile = [System.IO.Path]::GetTempFileName()
    $reqFile = $null
    $a = @('-s', '-o', $bodyFile, '-w', '%{http_code}', '-m', "$TimeoutSec", '-X', $Method)
    if ($HeadOnly) { $a = @('-s', '-I', '-o', $bodyFile, '-w', '%{http_code}', '-m', "$TimeoutSec") }
    if ($Insecure) { $a += '-k' }
    foreach ($k in $Headers.Keys) { $a += @('-H', "$($k): $($Headers[$k])") }
    if ($null -ne $JsonBody) {
        $reqFile = [System.IO.Path]::GetTempFileName()
        $json = $JsonBody; if ($JsonBody -isnot [string]) { $json = $JsonBody | ConvertTo-Json -Depth 10 -Compress }
        [System.IO.File]::WriteAllText($reqFile, $json, (New-Object System.Text.UTF8Encoding($false)))
        $a += @('-H', 'Content-Type: application/json', '--data-binary', "@$reqFile")
    }
    foreach ($f in $Form) { $a += @('-F', $f) }
    $a += $Url
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $code = & $script:Curl @a
    $sw.Stop()
    $body = [System.IO.File]::ReadAllText($bodyFile)
    Remove-Item $bodyFile -Force -ErrorAction SilentlyContinue
    if ($reqFile) { Remove-Item $reqFile -Force -ErrorAction SilentlyContinue }
    $obj = $null
    try { if ($body -and -not $HeadOnly) { $obj = $body | ConvertFrom-Json } } catch { $obj = $null }
    $c = 0; [void][int]::TryParse("$code", [ref]$c)
    return [pscustomobject]@{ Code = $c; Body = $body; Json = $obj; Ms = [math]::Round($sw.Elapsed.TotalMilliseconds, 1) }
}

function Get-RagAuthHeader {
    $k = Get-DotEnvValue 'RAG_API_KEY'
    if ($k) { return @{ 'X-API-Key' = $k } } else { return @{} }
}

function Get-ContainerState {
    param([string]$Name)
    $s = Invoke-Docker inspect -f '{{.State.Status}}/{{if .State.Health}}{{.State.Health.Status}}{{end}}' $Name 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $s) { return 'missing' }
    return "$s".Trim()
}

function Write-Step { param([string]$Text) Write-Host "`n== $Text" }
