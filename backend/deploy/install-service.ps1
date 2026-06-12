param(
  [string]$ServiceName = 'DenshiWeb',
  [int]$Port = 8080,
  [string]$NssmPath = 'C:\\nssm\\nssm.exe',
  [string]$PythonPath = 'C:\\Users\\KENMA5\\AppData\\Local\\Programs\\Python\\Python313\\python.exe'
)

function Ensure-Admin {
  $id = [Security.Principal.WindowsIdentity]::GetCurrent()
  $p = New-Object Security.Principal.WindowsPrincipal($id)
  if (-not $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host 'Requesting Administrator privileges...' -ForegroundColor Yellow
    $args = @('-NoProfile','-ExecutionPolicy','Bypass','-File',"$PSCommandPath",'-ServiceName', $ServiceName,'-Port', $Port,'-NssmPath', $NssmPath,'-PythonPath', $PythonPath)
    Start-Process powershell -Verb RunAs -ArgumentList $args
    exit 0
  }
}

Ensure-Admin

$backend = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$logs = (Resolve-Path (Join-Path $backend 'logs\\service')).Path
New-Item -ItemType Directory -Force $logs | Out-Null

if (-not (Test-Path $NssmPath)) { throw "nssm not found: $NssmPath" }
if (-not (Test-Path $PythonPath)) { throw "python not found: $PythonPath" }

$out = Join-Path $logs 'stdout.log'
$err = Join-Path $logs 'stderr.log'
$args = "-m uvicorn app.main:app --host 0.0.0.0 --port $Port --workers 1"

Write-Host "Installing service: $ServiceName" -ForegroundColor Cyan
Write-Host "  Dir:  $backend"
Write-Host "  Py:   $PythonPath"
Write-Host "  Args: $args"

# If service exists, remove first
& $NssmPath status $ServiceName *> $null
if ($LASTEXITCODE -eq 0) {
  Write-Host 'Service already exists - removing (nssm remove confirm)...' -ForegroundColor Yellow
  & $NssmPath stop $ServiceName *> $null
  & $NssmPath remove $ServiceName confirm
}

& $NssmPath install $ServiceName $PythonPath $args
& $NssmPath set $ServiceName AppDirectory $backend
& $NssmPath set $ServiceName AppStdout $out
& $NssmPath set $ServiceName AppStderr $err
& $NssmPath set $ServiceName AppRotateFiles 1
& $NssmPath set $ServiceName AppRotateOnline 1
& $NssmPath set $ServiceName AppRotateSeconds 86400
& $NssmPath set $ServiceName AppRotateBytes 10485760
& $NssmPath set $ServiceName DisplayName '電子データ WEB'
& $NssmPath set $ServiceName Description '電子データWEB (FastAPI) - LAN host on this PC'

# Start automatically
sc.exe config $ServiceName start= auto | Out-Null

Write-Host 'Starting service...' -ForegroundColor Cyan
& $NssmPath start $ServiceName

Write-Host 'Done.' -ForegroundColor Green
Write-Host "Check: http://127.0.0.1:$Port/api/health"
