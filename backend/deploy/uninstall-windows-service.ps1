# Remove DenshiWeb Windows Service. Requires Administrator.
#Requires -RunAsAdministrator
param([string]$ServiceName = 'DenshiWeb')

$ErrorActionPreference = 'Stop'
$nssm = & (Join-Path $PSScriptRoot 'get-nssm.ps1')

$existing = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
if (-not $existing) {
    Write-Host "Service not found: $ServiceName"
    exit 0
}

& $nssm stop $ServiceName confirm
Start-Sleep 2
& $nssm remove $ServiceName confirm
Write-Host "Removed: $ServiceName"
