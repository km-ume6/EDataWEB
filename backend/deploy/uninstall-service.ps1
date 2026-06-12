param(
  [string]$ServiceName = 'DenshiWeb',
  [string]$NssmPath = 'C:\\nssm\\nssm.exe'
)
function Ensure-Admin {
  $id = [Security.Principal.WindowsIdentity]::GetCurrent()
  $p = New-Object Security.Principal.WindowsPrincipal($id)
  if (-not $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host 'Requesting Administrator privileges...' -ForegroundColor Yellow
    $args = @('-NoProfile','-ExecutionPolicy','Bypass','-File',"$PSCommandPath",'-ServiceName', $ServiceName,'-NssmPath', $NssmPath)
    Start-Process powershell -Verb RunAs -ArgumentList $args
    exit 0
  }
}
Ensure-Admin
if (-not (Test-Path $NssmPath)) { throw "nssm not found: $NssmPath" }
Write-Host "Stopping/removing service: $ServiceName" -ForegroundColor Cyan
& $NssmPath stop $ServiceName *> $null
& $NssmPath remove $ServiceName confirm
Write-Host 'Done.' -ForegroundColor Green
