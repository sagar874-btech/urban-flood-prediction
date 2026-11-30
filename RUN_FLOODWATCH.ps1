$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path 'backend\.venv\Scripts\python.exe') -or -not (Test-Path 'backend\.env') -or -not (Test-Path 'frontend\node_modules')) { throw 'Run scripts/setup_windows.ps1 first.' }
foreach ($script in @('start_backend.ps1','start_frontend.ps1')) {
    $path = Join-Path $PSScriptRoot "scripts\$script"
    Start-Process powershell.exe -ArgumentList "-NoExit -ExecutionPolicy Bypass -File `"$path`""
}
Write-Host 'Frontend: http://localhost:5173 | Research: http://localhost:5173/research | API: http://localhost:8000/docs'
Write-Host 'Open the frontend URL after both terminals report that the servers are running. Close both server windows or press Ctrl+C to stop.'
