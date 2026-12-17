<#
.SYNOPSIS  First-time setup on Windows 11: checks Docker Desktop, WSL2 and RAM, then creates .env with random secrets.
.EXAMPLE   powershell -ExecutionPolicy Bypass -File .\scripts\windows\setup.ps1
.EXAMPLE   .\scripts\windows\setup.ps1 -OutFile $env:TEMP\test.env     # dry run, never touches the real .env
Never overwrites an existing .env unless -Force is given. Works in Windows PowerShell 5.1 and PowerShell 7+.
#>
[CmdletBinding()]
param(
    [string]$OutFile = '',
    [switch]$Force,
    [switch]$WithAppKey,
    [int]$MinRamGB = 8
)
. "$PSScriptRoot\common.ps1"
if (-not $OutFile) { $OutFile = Join-Path $script:ProjectRoot '.env' }
$warn = 0

Write-Step 'Host'
Write-Host ("PowerShell {0} ({1}) on {2}" -f $PSVersionTable.PSVersion, $PSVersionTable.PSEdition, [System.Environment]::OSVersion.VersionString)
if ($script:RunningOnWindows) {
    $os = Get-CimInstance Win32_OperatingSystem
    Write-Host ("Windows: {0} build {1}" -f $os.Caption, $os.BuildNumber)
    if ([int]$os.BuildNumber -lt 22000) { Write-Warning 'Windows 11 (build 22000+) is the tested target; Windows 10 22H2 with WSL2 usually works too.'; $warn++ }
    $ramGB = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
} else {
    Write-Host 'Not Windows: Windows-only checks (WSL2, build number) are skipped.'
    $kb = [double]((Get-Content /proc/meminfo | Where-Object { $_ -like 'MemTotal*' }) -replace '[^0-9]', '')
    $ramGB = [math]::Round($kb / 1MB, 1)
}
Write-Host "Physical RAM: $ramGB GB (minimum $MinRamGB GB, recommended 16 GB)"
if ($ramGB -lt $MinRamGB) { Write-Warning "Less than $MinRamGB GB RAM: qwen2.5:3b answers may be very slow or fail."; $warn++ }

Write-Step 'WSL2'
if ($script:RunningOnWindows) {
    $wsl = (& wsl.exe --status 2>&1 | Out-String) -replace "`0", ''
    if ($LASTEXITCODE -ne 0) { Write-Warning 'wsl --status failed. Run "wsl --install" in an admin terminal, reboot, then start Docker Desktop.'; $warn++ }
    else { Write-Host ($wsl.Trim()) }
    $wslcfg = Join-Path $env:USERPROFILE '.wslconfig'
    if (Test-Path $wslcfg) { Write-Host "Found $wslcfg :"; Get-Content $wslcfg | ForEach-Object { Write-Host "  $_" } }
    else { Write-Host 'No %USERPROFILE%\.wslconfig: WSL2 may use up to 50% of RAM (fine for 16 GB PCs). See docs for memory guidance.' }
} else { Write-Host 'SKIP (not Windows)' }

Write-Step 'Docker'
$ver = Invoke-Docker version --format '{{.Server.Version}}' 2>$null
if ($LASTEXITCODE -ne 0 -or -not $ver) { Write-Error 'Docker engine not reachable. Start Docker Desktop (WSL2 backend) and wait for "Engine running", then re-run.' }
$cv = Invoke-Docker compose version --short 2>$null
$memB = Invoke-Docker info --format '{{.MemTotal}}' 2>$null
$cpus = Invoke-Docker info --format '{{.NCPU}}' 2>$null
$osType = Invoke-Docker info --format '{{.OSType}}' 2>$null
Write-Host ("Docker engine {0}, Compose {1}, OSType {2}, CPUs {3}, memory available to Docker {4} GB" -f $ver, $cv, $osType, $cpus, [math]::Round([double]$memB / 1GB, 1))
if ("$osType".Trim() -ne 'linux') { Write-Error 'Docker must run Linux containers (Docker Desktop > switch to Linux containers).' }
if ([double]$memB -lt 6GB) { Write-Warning 'Docker has < 6 GB RAM. Raise the WSL2 memory limit in %USERPROFILE%\.wslconfig (memory=8GB or more), then "wsl --shutdown".'; $warn++ }

Write-Step '.env'
if ((Test-Path $OutFile) -and -not $Force) {
    Write-Host "$OutFile already exists - not overwriting (use -Force to regenerate secrets)."
} else {
    $example = Join-Path $script:ProjectRoot '.env.example'
    $lines = Get-Content -Path $example
    $q = Get-RandomHex 32
    $out = foreach ($l in $lines) {
        if ($l -like 'QDRANT_API_KEY=*') { "QDRANT_API_KEY=$q" }
        elseif ($WithAppKey -and $l -like 'RAG_API_KEY=*') { "RAG_API_KEY=$(Get-RandomHex 24)" }
        else { $l }
    }
    # UTF-8 without BOM + LF line endings (a BOM would break the first key for docker compose)
    [System.IO.File]::WriteAllText($OutFile, (($out -join "`n") + "`n"), (New-Object System.Text.UTF8Encoding($false)))
    if ($script:RunningOnWindows) { & icacls.exe $OutFile /inheritance:r /grant:r "$($env:USERNAME):(R,W)" | Out-Null }
    elseif (Get-Command chmod -ErrorAction SilentlyContinue) { & chmod 600 $OutFile }
    $extra = ''; if ($WithAppKey) { $extra = ' and RAG_API_KEY' }
    Write-Host "Created $OutFile with a random 64-hex-char QDRANT_API_KEY$extra (owner-only permissions)."
}
Write-Host "`nSetup finished with $warn warning(s). Next: .\scripts\windows\start.ps1"
exit 0
