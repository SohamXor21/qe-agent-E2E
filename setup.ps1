# One-time setup for the QE Automation Agent System (Windows PowerShell).
# Run from this folder:  powershell -ExecutionPolicy Bypass -File .\setup.ps1
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
Write-Host "`n== QE Agent System setup ==  ($PSScriptRoot)`n"

$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { Write-Host "Python 3.10+ not found. Install it from python.org and re-run." -ForegroundColor Red; exit 1 }
python --version

if (-not (Test-Path ".venv")) { Write-Host "Creating .venv ..."; python -m venv .venv }
$vpy = ".\.venv\Scripts\python.exe"

Write-Host "Installing pytest (optional, for self-tests) ..."
try { & $vpy -m pip install --quiet pytest } catch { Write-Host "pytest install skipped (offline?)" -ForegroundColor Yellow }

if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env"; Write-Host "Created .env from .env.example - edit QA_BASE_URL." }

& $vpy -m qe_agent sync-agents
Write-Host "`n-- Offline demo (mock AI, fake test runner) --"
& $vpy -m qe_agent --config qe_config.demo.json run DEMO-1 --no-publish
Write-Host "`n-- Environment check for the real setup --"
& $vpy -m qe_agent doctor

Write-Host "`nNext:" -ForegroundColor Green
Write-Host "  1. Edit qe_config.json -> framework_repo (path to your Playwright+Cucumber+Java project)"
Write-Host "  2. kiro-cli login        (or sign in to GitHub Copilot CLI)"
Write-Host "  3. .\.venv\Scripts\python.exe -m qe_agent doctor"
Write-Host "  4. .\.venv\Scripts\python.exe -m qe_agent run DEMO-1"
