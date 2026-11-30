<# One command: download REAL data, train, load real zone attributes. Needs internet; takes ~10-30 minutes the first time.
   Usage (repo root, venv active):
     .\scripts\use_real_data.ps1 -Events data\events.csv -Coverage data\observation_coverage.csv -Zones data\geojson\zones_verified.geojson -Reference data\geojson\reference_boundary.geojson -SourceReviewed
     .\scripts\use_real_data.ps1 -HeavyRainOnly                # heavy-rain nowcast (NOT a flood model)
   NOT VERIFIED - written without internet access. #>
param([string]$Events = "", [string]$Coverage = "", [int]$Years = 10, [double]$RainThreshold3h = 30, [switch]$HeavyRainOnly, [string]$Zones = "", [string]$Reference = "", [switch]$SourceReviewed)
$ErrorActionPreference = "Stop"; Set-Location (Split-Path -Parent $PSScriptRoot)
if (!$Events -and !$HeavyRainOnly) { throw 'Provide -Events and -Coverage, or explicitly choose -HeavyRainOnly (not a flood model).' }
if ($Events -and $HeavyRainOnly) { throw 'Select either event-labelled flood training or heavy-rain training, not both.' }
Write-Warning 'Stop the backend before training/importing new static attributes. Back up your database and ml folder.'
$args1 = @("scripts\build_training_data.py", "--years", $Years, "--rain-threshold-3h", $RainThreshold3h)
if ($Events) { if (!$Coverage -or !$Zones -or !$Reference -or !$SourceReviewed) { throw "Supply -Coverage, -Zones, -Reference and -SourceReviewed after independent source review" }; $args1 += @("--events", $Events, "--coverage", $Coverage, "--zones", $Zones, "--reference", $Reference, "--source-reviewed") }
python @args1;                                                   if ($LASTEXITCODE) { throw "data build failed" }
$stage = Join-Path (Get-Location) ("ml\staging-" + (Get-Date -Format "yyyyMMddHHmmss"))
python scripts\train_model.py --data data\processed\training_data.csv --out $stage
if ($LASTEXITCODE) { throw 'Training failed; current active model unchanged' }
Push-Location backend
try {
    if ($Events) { python ..\scripts\import_geodata.py ..\data\processed\zones_real.geojson --update --strict --real --source "Reviewed GIS inputs (see GeoJSON provenance)" --license "See source documentation" } else { python ..\scripts\import_geodata.py ..\data\processed\zones_real.geojson --update --strict --source "Approximate Open-Meteo DEM + OpenStreetMap" --license "CC BY 4.0 / ODbL" }
    if ($LASTEXITCODE) { throw "GIS import failed" }
} finally { Pop-Location }
# Publish only after training and GIS import finish. Backend must remain stopped until this completes.
python scripts\activate_model.py $stage
if ($LASTEXITCODE) { throw 'Activation failed; restore the backed-up GIS database before starting backend' }
python scripts\generate_model_card.py
if ($LASTEXITCODE) { throw "Model card generation failed" }
Write-Host "`nDone. RESTART the backend so it loads the new model and zone attributes." -ForegroundColor Green
