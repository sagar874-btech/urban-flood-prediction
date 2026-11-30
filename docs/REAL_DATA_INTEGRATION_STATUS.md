# Real data integration follow-up — 27 November 2026

## Completed in this revision
- Reviewed flood-event training now requires explicit zone and independent reference GeoJSON, verified timed event and observation coverage CSVs, and an independent source-review acknowledgement. This is a structural gate, not a certificate of authenticity.
- Reviewed polygons are preserved instead of regenerated as squares. Historical weather is requested at the same representative point used by the GIS importer; reviewed terrain attributes are carried into training and the exported GIS layer. Historical flood frequency is recomputed using only events before the modelling period.
- Overlapping zones and missing explicit real geometry/provenance flags fail validation. The importer refuses approximate updates over reviewed zones. Heavy-rain-only mode remains distinct from flood-event training.
- The training entry point refuses a real-flood dataset missing the required review metadata. Source assertions are not independent verification.
- Regression tests: 61 passed; new tests use synthetic fixtures and verify structural behaviour, not real-world accuracy.

## Acquisition attempts
Direct HTTPS requests to data.opencity.in, raw.githubusercontent.com, archive-api.open-meteo.com and zenodo.org all failed at DNS resolution in the execution environment. Public source descriptions were accessible through web search, but the actual data files were not acquired. No real model was trained, no actual GIS attribute accuracy was measured, and the active synthetic model remains unchanged.

New source lead: CAG Karnataka Report 8 of 2025, Chapter V (https://saiindia.gov.in/uploads/download_audit_report/2025/REPORT-8-OF-2025---ENGLISH-0694389fd547e10.69426873.pdf), which describes missing equipment location/data records at the time of audit. Do not assume historical sensor coverage is available simply because sensors were installed. Ward data catalogue: https://github.com/Vonter/blr-gba-data (ODbL); a ward is not necessarily a neighbourhood. Establish and document the study-unit mapping before training.

## Next executable step on a connected machine
Supply independently reviewed files (do not fill missing times or dry periods from assumptions):
- data/events.csv: date, area, start_hour, end_hour, severity, source_url, verified; exact IST intervals, including historical periods where available.
- data/observation_coverage.csv: area, start_ist, end_ist, source_url, verified; continuous flood-monitoring intervals, not rainfall-only coverage.
- data/geojson/zones_verified.geojson: 12 non-overlapping real study units with matching names, explicit is_sample=false and polygon_is_approximate=false, source_url, attributes_source, elevation_m, slope_deg, drain_dist_km, impervious_pct, hist_flood_freq (can be a documented preliminary value; recomputed for training).
- data/geojson/reference_boundary.geojson: independent polygon reference. EPSG:4326 for both GeoJSONs; confirm boundary vintage, zone correspondence, elevation datum, drainage distance and land-cover methodology independently.

From root, activate backend venv, stop backend, back up database and ml directory, and run:

```powershell
python scripts/validate_real_inputs.py --zones data/geojson/zones_verified.geojson --reference data/geojson/reference_boundary.geojson --events data/events.csv --coverage data/observation_coverage.csv
.\scripts\use_real_data.ps1 -Events data\events.csv -Coverage data\observation_coverage.csv -Zones data\geojson\zones_verified.geojson -Reference data\geojson\reference_boundary.geojson -SourceReviewed -Years 10
```

Only use -SourceReviewed after actual independent review. The external download, Windows wrapper, training on real data and activation have not been executed end to end. If activation fails after GIS import, restore the backed-up database before restarting. A structural pass cannot replace field/source validation or real model evaluation. Keep the experimental warning until a properly evaluated real-data model is available.
