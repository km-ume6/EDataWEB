# LAN server for project members (single host PC). See docs/lan-deployment.md
param(
    [int]$Port = 8080,
    [switch]$Seed,
    [switch]$ShowFirewallHint
)

$ErrorActionPreference = 'Stop'
$BackendRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $BackendRoot

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error 'python not found. Install Python 3 and add to PATH.'
}

Write-Host "Working dir: $BackendRoot"
Write-Host "Starting uvicorn on 0.0.0.0:$Port (no reload)"
Write-Host ''

if ($Seed) {
    Write-Host 'Running seed...'
    python -m app.seed
    Write-Host ''
}

& (Join-Path $PSScriptRoot 'show-access-url.ps1') -Port $Port

if ($ShowFirewallHint) {
    Write-Host 'First time: run open-firewall.ps1 as Administrator'
    Write-Host ''
}

Write-Host 'Stop with Ctrl+C'
Write-Host ''

python -m uvicorn app.main:app --host 0.0.0.0 --port $Port --workers 1
