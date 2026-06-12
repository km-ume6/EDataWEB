param([int]$Port = 8080, [string]$ServiceName = 'DenshiWeb')

$svc = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
if ($svc) {
    Write-Host "Service $ServiceName : $($svc.Status) (StartType: $($svc.StartType))"
} else {
    Write-Host "Service $ServiceName : not installed"
}

try {
    $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/api/health" -UseBasicParsing -TimeoutSec 5
    Write-Host "HTTP health: OK"
} catch {
    Write-Host "HTTP health: FAIL"
}

& (Join-Path $PSScriptRoot 'show-access-url.ps1') -Port $Port
