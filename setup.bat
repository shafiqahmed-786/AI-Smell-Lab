@echo off
REM AI Smell Lab 2.1 - one-time setup (Windows). Written for cmd.exe; NOT executed in the authoring sandbox (Linux).
setlocal
cd /d "%~dp0"
echo ============================================================
echo  AI Smell Lab 2.1 - setup
echo ============================================================

where python >nul 2>nul
if errorlevel 1 ( echo [X] Python was not found on PATH. Install Python 3.11+ from https://www.python.org/downloads/ and tick "Add python.exe to PATH". & exit /b 1 )
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if errorlevel 1 ( echo [X] Python 3.11 or newer is required. & python --version & exit /b 1 )
echo [OK] Python found:
python --version

where node >nul 2>nul
if errorlevel 1 ( echo [X] Node.js was not found on PATH. Install Node.js 20 LTS or newer from https://nodejs.org/ & exit /b 1 )
where npm >nul 2>nul
if errorlevel 1 ( echo [X] npm was not found on PATH. Reinstall Node.js. & exit /b 1 )
node -e "process.exit(Number(process.versions.node.split('.')[0]) >= 20 ? 0 : 1)"
if errorlevel 1 ( echo [X] Node.js 20 or newer is required. & node --version & exit /b 1 )
echo [OK] Node.js found:
node --version

if not exist ".venv\Scripts\python.exe" (
  echo Creating Python virtual environment in .venv ...
  python -m venv .venv
  if errorlevel 1 ( echo [X] Could not create the virtual environment. & exit /b 1 )
)
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
echo Installing Python dependencies (CPU-only) ...
pip install -r requirements-api.txt
if errorlevel 1 ( echo [X] Python dependency installation failed. Check your internet connection and the messages above. & exit /b 1 )

echo Installing frontend packages ...
pushd frontend
if exist package-lock.json ( call npm ci ) else ( echo No package-lock.json is committed; running "npm install" ^(this creates one^). & call npm install )
if errorlevel 1 ( echo [X] npm install failed. & popd & exit /b 1 )
echo Building the production frontend (a few minutes the first time) ...
call npm run build
if errorlevel 1 ( echo [X] "npm run build" failed. You can still use "run.bat dev" after fixing the error above. & popd & exit /b 1 )
popd

echo Verifying data and model artifacts ...
python -m smell_lab.cli verify
if errorlevel 1 ( echo [X] Artifact verification failed. & exit /b 1 )
python -m api.check
if errorlevel 1 ( echo [X] Backend self-check failed. & exit /b 1 )

echo.
echo [OK] Setup complete. Start the application with run.bat
exit /b 0
