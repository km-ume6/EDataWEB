# Show URLs for LAN members (messages in docs/lan-deployment.md)
param([int]$Port = 8080)

function Get-LanIpv4 {
    $fromConfig = @(
        Get-NetIPConfiguration -ErrorAction SilentlyContinue |
            Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq 'Up' } |
            ForEach-Object { $_.IPv4Address.IPAddress }
    )
    if ($fromConfig.Count -gt 0) {
        return $fromConfig | Select-Object -Unique
    }
    return @(
        Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
            Where-Object { $_.IPAddress -notlike '127.*' } |
            Select-Object -ExpandProperty IPAddress -Unique
    )
}

Write-Host ''
Write-Host '=== Denshi WEB URLs ===' -ForegroundColor Cyan
Write-Host ('  This PC:   http://127.0.0.1:{0}/' -f $Port) -ForegroundColor Green

$ips = @(Get-LanIpv4)
if ($ips.Count -eq 0) {
    Write-Host '  Share:     (no LAN IP - run ipconfig)' -ForegroundColor Yellow
} else {
    foreach ($ip in $ips) {
        Write-Host ('  Share:     http://{0}:{1}/' -f $ip, $Port) -ForegroundColor Green
    }
}
Write-Host ('  Health:    http://127.0.0.1:{0}/api/health' -f $Port)
Write-Host ''
