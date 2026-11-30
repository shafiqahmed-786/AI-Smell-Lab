@echo off
REM AI Smell Lab 2.1 - start API (127.0.0.1:8000) and web UI (127.0.0.1:3000) in two windows.
REM Usage: run.bat          production server (needs setup.bat to have built the frontend)
REM        run.bat dev      Next.js dev server (hot reload, slower first load)
REM Written for cmd.exe; NOT executed in the authoring sandbox (Linux).
setlocal
cd /d "%~dp0"
if not exist "frontend\node_modules" ( echo [X] Frontend packages missing. Run setup.bat first. & exit /b 1 )
set "MODE=start"
if /i "%~1"=="dev" set "MODE=dev"
if /i "%MODE%"=="start" if not exist "frontend\.next" ( echo No production build found - falling back to the dev server. & set "MODE=dev" )

REM Use venv Python if available, fall back to global Python
set "PYEXE=python"
if exist ".venv\Scripts\python.exe" set "PYEXE=%~dp0.venv\Scripts\python.exe"

start "AI Smell Lab API" cmd /k ""%PYEXE%" -m api --host 127.0.0.1 --port 8000"
start "AI Smell Lab Web" cmd /k "cd /d "%~dp0frontend" && npm run %MODE%"

echo Waiting for the services (the first API start loads the models, ~5-20 s) ...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\wait-for.ps1" -Url "http://127.0.0.1:8000/api/v1/health" -Name "API (docs: http://localhost:8000/docs)" -TimeoutSec 180
if errorlevel 1 ( echo [X] The API did not become healthy. Look at the "AI Smell Lab API" window. & exit /b 1 )
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\wait-for.ps1" -Url "http://127.0.0.1:3000" -Name "Web UI" -TimeoutSec 240
if errorlevel 1 ( echo [X] The web UI did not start. Look at the "AI Smell Lab Web" window. & exit /b 1 )
echo.
echo  Open  http://localhost:3000   (stop everything with stop.bat)
start "" "http://localhost:3000"
exit /b 0
