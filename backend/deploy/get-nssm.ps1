# Download NSSM if not bundled. Public domain: https://nssm.cc/
$ErrorActionPreference = 'Stop'
$toolsDir = Join-Path $PSScriptRoot 'tools'
$nssmExe = Join-Path $toolsDir 'nssm.exe'

if (Test-Path $nssmExe) {
    Write-Output $nssmExe
    exit 0
}

$inPath = Get-Command nssm -ErrorAction SilentlyContinue
if ($inPath) {
    Write-Output $inPath.Source
    exit 0
}

New-Item -ItemType Directory -Force -Path $toolsDir | Out-Null
$zip = Join-Path $env:TEMP 'nssm-2.24.zip'
$url = 'https://nssm.cc/release/nssm-2.24.zip'

Write-Host "Downloading NSSM..."
Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
Expand-Archive -Path $zip -DestinationPath $toolsDir -Force
$extracted = Get-ChildItem -Path $toolsDir -Recurse -Filter 'nssm.exe' |
    Where-Object { $_.FullName -match 'win64' } |
    Select-Object -First 1
if (-not $extracted) {
    throw 'nssm.exe not found in downloaded archive'
}
Copy-Item $extracted.FullName $nssmExe -Force
Remove-Item $zip -Force -ErrorAction SilentlyContinue
Write-Host "NSSM ready: $nssmExe"
Write-Output $nssmExe
