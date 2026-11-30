# AI Smell Lab 2.1 - one-time setup (PowerShell equivalent of setup.bat).
# NOT executed in the authoring sandbox (Linux, no PowerShell).  Run:  powershell -ExecutionPolicy Bypass -File .\setup.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Fail($msg) { Write-Host "[X] $msg" -ForegroundColor Red; exit 1 }
function Ok($msg) { Write-Host "[OK] $msg" -ForegroundColor Green }

Write-Host "AI Smell Lab 2.1 - setup"
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Fail "Python was not found on PATH. Install Python 3.10+ from https://www.python.org/downloads/" }
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if ($LASTEXITCODE -ne 0) { Fail "Python 3.10 or newer is required." }
Ok ("Python " + (python --version))

if (-not (Get-Command node -ErrorAction SilentlyContinue)) { Fail "Node.js was not found on PATH. Install Node.js 20 LTS+ from https://nodejs.org/" }
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { Fail "npm was not found on PATH." }
node -e "process.exit(Number(process.versions.node.split('.')[0]) >= 20 ? 0 : 1)"
if ($LASTEXITCODE -ne 0) { Fail "Node.js 20 or newer is required." }
Ok ("Node " + (node --version))

if (-not (Test-Path ".venv\Scripts\python.exe")) { Write-Host "Creating .venv ..."; python -m venv .venv; if ($LASTEXITCODE -ne 0) { Fail "venv creation failed" } }
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $py -m pip install --upgrade pip
& $py -m pip install -r requirements-api.txt
if ($LASTEXITCODE -ne 0) { Fail "Python dependency installation failed." }

Push-Location frontend
if (Test-Path package-lock.json) { npm ci } else { Write-Host "No package-lock.json committed; running npm install."; npm install }
if ($LASTEXITCODE -ne 0) { Pop-Location; Fail "npm install failed." }
npm run build
if ($LASTEXITCODE -ne 0) { Pop-Location; Fail "npm run build failed (you can still use 'run.bat dev')." }
Pop-Location

& $py -m smell_lab.cli verify
if ($LASTEXITCODE -ne 0) { Fail "Artifact verification failed." }
& $py -m api.check
if ($LASTEXITCODE -ne 0) { Fail "Backend self-check failed." }
Ok "Setup complete. Start the application with run.bat"
