@echo off
net session >nul 2>&1
if %errorLevel% neq 0 (
    powershell -NoProfile -Command "Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File \"\"%~dp0uninstall-windows-service.ps1\"\"'"
    exit /b 0
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0uninstall-windows-service.ps1"
pause
