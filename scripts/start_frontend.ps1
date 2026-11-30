$ErrorActionPreference = 'Stop'
Set-Location (Join-Path (Split-Path -Parent $PSScriptRoot) 'frontend')
if (-not (Test-Path 'node_modules')) { throw 'Run scripts/setup_windows.ps1 first.' }
& npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
if ($LASTEXITCODE -ne 0) { throw 'Frontend exited with an error.' }
