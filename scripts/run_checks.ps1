<# Runs every automated check and prints PASS/FAIL per step. Run from repo root. #>
$root = Split-Path -Parent $PSScriptRoot; Set-Location $root
$py = "backend\.venv\Scripts\python.exe"; if (Test-Path $py) { $py = (Resolve-Path $py).Path } else { $py = "python" }
$results = @()
function Step($name, [scriptblock]$cmd) {
  Write-Host "==> $name" -ForegroundColor Cyan
  & $cmd; $code = $LASTEXITCODE; $script:results += [pscustomobject]@{ Step = $name; Result = $(if ($code -eq 0) { "PASS" } elseif ($code -eq 3) { "SKIPPED" } else { "FAIL" }) }
}
Step "Backend compiles"        { & $py -m compileall -q backend\app }
Step "Backend tests (pytest)"  { Push-Location backend; & $py -m pytest -q; $c = $LASTEXITCODE; Pop-Location; $global:LASTEXITCODE = $c }
Step "Frontend type-check"     { Push-Location frontend; npx.cmd tsc --noEmit; $c = $LASTEXITCODE; Pop-Location; $global:LASTEXITCODE = $c }
Step "Frontend tests (vitest)" { Push-Location frontend; npm.cmd test; $c = $LASTEXITCODE; Pop-Location; $global:LASTEXITCODE = $c }
Step "Historical research verification" { & $py scripts\check_historical_reports.py }
Step "Live API smoke test (needs API on :8000)" { & $py tests\test_smoke_live.py }
$results | Format-Table -AutoSize
if ($results.Result -contains "FAIL") { exit 1 }
