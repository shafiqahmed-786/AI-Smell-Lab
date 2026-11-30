@echo off
REM Stops whatever is listening on the API (8000) and web (3000) ports and closes the two console windows.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\stop.ps1"
taskkill /FI "WINDOWTITLE eq AI Smell Lab API*" /T /F >nul 2>nul
taskkill /FI "WINDOWTITLE eq AI Smell Lab Web*" /T /F >nul 2>nul
echo Stopped.
exit /b 0
