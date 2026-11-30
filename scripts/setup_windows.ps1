<#  FLOODWATCH AI - Windows 10/11 manual setup (Mode B). Run from the repo root in PowerShell:
      Set-ExecutionPolicy -Scope Process Bypass; .\scripts\setup_windows.ps1
    NOT VERIFIED on a real Windows machine - written without one. Report issues via README > Troubleshooting. #>
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Need($cmd, $hint) { if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) { throw "$cmd not found. $hint" } }
Need node "Install Node.js 22.12+ or 24 LTS from https://nodejs.org/."
$pythonCommand = 'python'
$pythonArgs = @()
if (Get-Command py -ErrorAction SilentlyContinue) {
    $probe = & py -3.13 -c "import sys; print(sys.version_info[:2])" 2>$null
    if ($LASTEXITCODE -eq 0) { $pythonCommand = 'py'; $pythonArgs = @('-3.13') }
}
Need $pythonCommand "Install Python 3.13 from https://www.python.org/downloads/."
$pyv = & $pythonCommand @pythonArgs -c "import sys; print('%d.%d' % sys.version_info[:2])"
if ($pyv -ne '3.13') { throw "Install Python 3.13 alongside your current Python (found $pyv). The packaged dependency/model versions were tested on 3.13." }

$nodev = (node --version).TrimStart('v')
if ([version]$nodev -lt [version]'22.12.0') { throw "Node.js 22.12+ required (found $nodev)." }
Write-Host "==> Python virtual environment" -ForegroundColor Cyan
if (-not (Test-Path "backend\.venv\Scripts\python.exe")) { & $pythonCommand @pythonArgs -m venv backend\.venv; if ($LASTEXITCODE) { throw "Virtual environment creation failed" } }
& backend\.venv\Scripts\python.exe -m pip install --upgrade pip
if ($LASTEXITCODE) { throw "pip upgrade failed" }
& backend\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r backend\requirements.txt -c backend\constraints-tested.txt
if ($LASTEXITCODE) { throw "Dependency installation failed. Use Python 3.13.5 for the tested constraint set or consult docs/MASTER_CORRECTIONS.md." }

Write-Host "==> Environment files" -ForegroundColor Cyan
if (-not (Test-Path "backend\.env")) {
    $secret = & backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
    if ($LASTEXITCODE) { throw 'Secret generation failed' }
    (Get-Content backend\.env.example -Raw).Replace('SECRET_KEY=replace-with-long-random-string', "SECRET_KEY=$secret") | Set-Content backend\.env -Encoding ASCII
}
if (-not (Test-Path "frontend\.env")) { Copy-Item frontend\.env.example frontend\.env }

Write-Host "==> Model (trains on SYNTHETIC data if no artifact exists)" -ForegroundColor Cyan
& backend\.venv\Scripts\python.exe scripts\check_model.py
if ($LASTEXITCODE -ne 0) {
    Write-Warning "Model unavailable. Existing artifacts are preserved. Use real-data training if applicable."
    $answer = Read-Host "Train a NEW synthetic demonstration model instead? Type YES to proceed"
    if ($answer -ceq 'YES') {
        & backend\.venv\Scripts\python.exe scripts\train_model.py
        if ($LASTEXITCODE -ne 0) { throw 'Training failed' }
        & backend\.venv\Scripts\python.exe scripts\check_model.py
        if ($LASTEXITCODE -ne 0) { throw 'Model verification failed' }
    } else { Write-Warning 'Continuing with weather-only monitoring; no model repair performed.' }
}

Write-Host "==> Database (SQLite fallback unless DATABASE_URL points to PostgreSQL)" -ForegroundColor Cyan
& backend\.venv\Scripts\python.exe scripts\migrate_db.py --adopt-legacy
if ($LASTEXITCODE) { throw 'Database migration failed; consult backup and migration guide' }
Push-Location backend
try { & .venv\Scripts\python.exe -m app.db.init_db; if ($LASTEXITCODE) { throw 'Database seed failed' } } finally { Pop-Location }

Write-Host "==> Frontend dependencies" -ForegroundColor Cyan
Push-Location frontend
try {
    if (Test-Path package-lock.json) { npm.cmd ci } else { npm.cmd install }
    if ($LASTEXITCODE) { throw 'Frontend dependency installation failed' }
    npm.cmd run build
    if ($LASTEXITCODE) { throw 'Frontend build failed' }
    npm.cmd test
    if ($LASTEXITCODE) { throw 'Frontend tests failed' }
    npm.cmd audit --audit-level=high
    if ($LASTEXITCODE) { Write-Warning 'Unresolved npm.cmd audit findings or audit unavailable. Local prototype only; do not deploy.' }
} finally { Pop-Location }

Write-Host "`nDone. Start the app in two terminals:" -ForegroundColor Green
Write-Host "  1) cd backend; .\.venv\Scripts\Activate.ps1; python -m uvicorn app.main:app --port 8000"
Write-Host "  2) cd frontend; npm run dev          -> http://localhost:5173"
Write-Host "API docs: http://localhost:8000/docs   Verify: .\scripts\run_checks.ps1"
