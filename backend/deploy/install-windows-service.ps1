# Install DenshiWeb as Windows Service (NSSM + uvicorn). Requires Administrator.
#Requires -RunAsAdministrator
param(
    [int]$Port = 8080,
    [string]$ServiceName = 'DenshiWeb',
    [string]$RootPath = '',
    [switch]$SkipFirewall
)

$ErrorActionPreference = 'Stop'
$DeployDir = $PSScriptRoot
$BackendRoot = (Resolve-Path (Join-Path $DeployDir '..')).Path
$LogDir = Join-Path $BackendRoot 'logs'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$python = (Get-Command python -ErrorAction Stop).Source
$nssm = & (Join-Path $DeployDir 'get-nssm.ps1')

Write-Host "Backend: $BackendRoot"
Write-Host "Python:  $python"
Write-Host "NSSM:    $nssm"

$existing = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
if ($existing) {
    Write-Host "Stopping existing service..."
    & $nssm stop $ServiceName confirm 2>$null
    Start-Sleep 2
    & $nssm remove $ServiceName confirm
    Start-Sleep 1
}

Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match 'uvicorn app\.main:app' } |
    ForEach-Object {
        Write-Host "Stopping uvicorn PID $($_.ProcessId)"
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
    }

$appParams = "-m uvicorn app.main:app --host 0.0.0.0 --port $Port --workers 1"

& $nssm install $ServiceName $python $appParams
& $nssm set $ServiceName AppDirectory $BackendRoot
& $nssm set $ServiceName DisplayName "Denshi Web (LAN)"
& $nssm set $ServiceName Description "Electronic data WEB - FastAPI/uvicorn for internal LAN"
& $nssm set $ServiceName Start SERVICE_AUTO_START
& $nssm set $ServiceName AppStdout (Join-Path $LogDir 'service-stdout.log')
& $nssm set $ServiceName AppStderr (Join-Path $LogDir 'service-stderr.log')
& $nssm set $ServiceName AppStdoutCreationDisposition 4
& $nssm set $ServiceName AppStderrCreationDisposition 4
& $nssm set $ServiceName AppRotateFiles 1
& $nssm set $ServiceName AppRotateBytes 1048576

if ($RootPath) {
    Write-Host "ROOT_PATH: $RootPath"
    & $nssm set $ServiceName AppEnvironmentExtra "DENSHI_WEB_ROOT_PATH=$RootPath"
}

if (-not $SkipFirewall) {
    & (Join-Path $DeployDir 'open-firewall.ps1') -Port $Port
}

Write-Host 'Starting service...'
& $nssm start $ServiceName
Start-Sleep 3

$svc = Get-Service -Name $ServiceName
Write-Host "Service status: $($svc.Status)"

try {
    $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/api/health" -UseBasicParsing -TimeoutSec 10
    Write-Host "Health check: OK ($($r.StatusCode))"
} catch {
    Write-Warning "Health check failed. See $LogDir\service-stderr.log"
}

& (Join-Path $DeployDir 'show-access-url.ps1') -Port $Port
Write-Host ''
Write-Host "Installed. Manage: services.msc -> $ServiceName"
Write-Host "Logs: $LogDir"
