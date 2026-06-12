@echo off
REM Run firewall setup as Administrator (required for LAN access)
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo Requesting Administrator...
    powershell -NoProfile -Command "Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File \"\"%~dp0open-firewall.ps1\"\" -Port 8080'"
    exit /b 0
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0open-firewall.ps1" -Port 8080
pause
