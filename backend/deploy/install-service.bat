@echo off
REM Install/Update service (runas)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-service.ps1" %*
