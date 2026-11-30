<# Run from project root after setup and starting both servers. Generates evidence, not a certification. #>
param([switch]$SkipBrowser,[switch]$SkipOnline)
$ErrorActionPreference = 'Continue'
$root=Split-Path -Parent $PSScriptRoot; Set-Location $root
$py=Join-Path $root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { throw 'Run scripts/setup_windows.ps1 first.' }
$out=Join-Path $root 'verification_output'; New-Item -ItemType Directory -Force $out | Out-Null
$results=@()
function Check($name,[scriptblock]$cmd) {
  Write-Host "==> $name" -ForegroundColor Cyan
  $global:LASTEXITCODE=0
  try { & $cmd 2>&1 | Tee-Object -FilePath (Join-Path $out "$name.txt"); $code=$LASTEXITCODE } catch { $_ | Out-File (Join-Path $out "$name.txt") -Append; $code=1 }
  $script:results += [pscustomobject]@{Check=$name;Status=$(if($code -eq 0){'PASS'}elseif($code -eq 3){'BLOCKED'}else{'FAIL'});ExitCode=$code}
}
Check 'versions' { & $py --version; node --version; npm.cmd --version }
Check 'backend_tests' { $oldDb=$env:DATABASE_URL; $oldScheduler=$env:SCHEDULER_ENABLED; $oldDemo=$env:DEMO_MODE; $testDb=Join-Path $out ('qa-'+[guid]::NewGuid().ToString()+'.db'); $env:DATABASE_URL='sqlite:///'+$testDb.Replace('\','/'); $env:SCHEDULER_ENABLED='false'; $env:DEMO_MODE='false'; Push-Location backend; try { & $py -m pytest -q; $c=$LASTEXITCODE } finally { Pop-Location; $env:DATABASE_URL=$oldDb; $env:SCHEDULER_ENABLED=$oldScheduler; $env:DEMO_MODE=$oldDemo }; $global:LASTEXITCODE=$c }
Check 'data_integrity' { & $py scripts/verify_release_data.py }
Check 'research_reproduction' { & $py scripts/check_research_v2.py }
Check 'model_robustness' { & $py scripts/verify_model_robustness.py }
Check 'frontend_build' { Push-Location frontend; try { npm.cmd run build; $c=$LASTEXITCODE } finally { Pop-Location }; $global:LASTEXITCODE=$c }
Check 'frontend_tests' { Push-Location frontend; try { npm.cmd test; $c=$LASTEXITCODE } finally { Pop-Location }; $global:LASTEXITCODE=$c }
Check 'http' { if($SkipOnline){ & $py scripts/verify_release_http.py }else{ & $py scripts/verify_release_http.py --weather } }
if (-not $SkipOnline) {
  Check 'npm_audit' { Push-Location frontend; try { npm.cmd audit --audit-level=high; $c=$LASTEXITCODE } finally { Pop-Location }; $global:LASTEXITCODE=$c }
  Check 'pip_check' { & $py -m pip check }
  Check 'pip_audit' { & $py -m pip_audit -r backend/requirements.txt -c backend/constraints-tested.txt }
} else { $results += [pscustomobject]@{Check='online audits and live weather';Status='NOT_RUN';ExitCode=3} }
if(-not $SkipBrowser){ Check 'browser' { & $py scripts/verify_browser.py } } else { $results += [pscustomobject]@{Check='browser';Status='NOT_RUN';ExitCode=3} }
$results | Export-Csv (Join-Path $out 'summary.csv') -NoTypeInformation
$results | Format-Table -AutoSize
Write-Host "Evidence saved in $out. No claim of operational validation."
if($results.Status -contains 'FAIL'){exit 1}; if($results.Status -contains 'BLOCKED' -or $results.Status -contains 'NOT_RUN'){exit 3}
