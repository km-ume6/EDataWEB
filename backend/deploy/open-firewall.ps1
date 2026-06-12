# Allow inbound TCP for LAN access. Run as Administrator.
#Requires -RunAsAdministrator
param([int]$Port = 8080)

$ruleName = "DenshiWeb-TCP-$Port"

$existing = Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
if ($existing) {
    Write-Host "Rule exists: $ruleName"
    Enable-NetFirewallRule -DisplayName $ruleName
} else {
    New-NetFirewallRule `
        -DisplayName $ruleName `
        -Direction Inbound `
        -Protocol TCP `
        -LocalPort $Port `
        -Action Allow `
        -Profile Any
    Write-Host "Created: $ruleName (all profiles)"
}

Write-Host 'Done. Members should use the Share URL from show-access-url.ps1'
