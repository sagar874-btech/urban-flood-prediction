# Real-data migration (not yet trained)

The active model remains the previous synthetic benchmark. No new empirical metrics have been generated. The archive API could not be resolved in the execution environment. The public flood-prone location map is a susceptibility resource, not an hourly event history: https://data.opencity.in/dataset/flooding-locations-in-bengaluru-urban . The Karnataka disaster management annual report describes the urban monitoring network: https://revenue.karnataka.gov.in/uploads/media_to_upload1712395448.pdf . Request timestamped observations and coverage from KSNDMC / municipal authorities.

`data/reported_flood_candidates.csv` contains five news-sourced candidate zone-date records. The dates indicate reported flooding, not established onset or end times. They are deliberately unverified for training; do not change the flags without evidence. Do not infer hours from rainfall or article publication times. Obtain enough independent events and complete observation intervals across chronological training, validation and test periods. The 20-positive/20-negative minimum per split is a software guard, not proof of statistical adequacy.

## Windows, from repository root with backend venv activated
1. Populate `data/events.csv` using `data/events_template.csv`. Each row needs a verified zone, date, start/end hours in IST and source URL. Overnight events can cross midnight. Review spatial match to the approximate zone polygons.
2. Populate `data/observation_coverage.csv` using `data/observation_coverage_template.csv`. Each row represents continuous monitoring of flooding (including confirmed absence), with local timestamps `YYYY-MM-DD HH:MM:SS`, a source URL and verified=true. Coverage must be supported by actual monitoring, not the presence of a weather measurement. Unknown hours are excluded from evaluation, while weather-only rows are retained for constructing backward-looking features. Observation coverage is asserted by the data provider, not automatically authenticated.
3. Stop the backend and back up `ml/` and the backend database. Run:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\use_real_data.ps1 -Events data\events.csv -Coverage data\observation_coverage.csv -Years 10
```

The script downloads Open-Meteo historical reanalysis, DEM elevation and OSM features; trains and evaluates; imports zone attributes from the backend working directory; and updates the model card. Internet and dependencies are required. These downloads and the full Windows workflow remain unverified. OSM land-use share is a proxy for impervious cover, and the current drainage-distance calculation uses nearest mapped vertices. Zone polygons remain illustrative. Historic flood frequency uses only pre-modelling events. Model results remain experimental pending independent validation.

For a separate historical-weather heavy-rain experiment without flood observations, use `python scripts\build_training_data.py --years 3` followed by `python scripts\train_model.py --data data\processed\training_data.csv --out ml\rain_experiment`. This does not replace the active model. It is not a flood predictor. The GUI synthetic warning must remain until an actual non-synthetic model is loaded. Do not revise the report's results until measured outputs are available.
