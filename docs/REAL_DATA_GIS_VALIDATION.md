# Real flood and GIS validation — 27 November 2026

## Actual local inspection
The bundled 12 illustrative geometries pass Shapely geometry validity checks; five polygon pairs overlap. All are sample geometries, not verified geographical boundaries. The five news-sourced candidate events have no accepted precise time intervals; no observation coverage file or independent reference boundary is supplied. See `data/real_input_validation.json` for the executed preflight. No model or database has been replaced.

## Source acquisition register
- KSNDMC: https://ksndmc.org/ — request historical water-level time series, station coordinates, measurement units, calibration/quality flags, inundation thresholds, observation gaps and station-to-zone mapping. Government documentation identifies a network of 26 urban water-level sensors: https://revenue.karnataka.gov.in/uploads/media_to_upload1712739726.pdf . Continuous rainfall alone does not establish flood-free coverage.
- OpenCity flood-prone locations: https://data.opencity.in/dataset/flooding-locations-in-bengaluru-urban — hotspot validation only; not hourly labels.
- Groundsource: https://zenodo.org/records/18647054 — date-level news-derived event polygons, global parquet (667.1 MB); not independently verified hourly observations. Do not convert date-only events to hourly labels.
- Ward boundary reference: https://github.com/Vonter/blr-gba-data — documented community-derived dataset; check vintage, licence and compare with official gazette. For 2023 boundaries see https://gist.github.com/Vonter/1a31ff6c48e1418736c81651981c99e1 . Do not equate a ward with an entire named neighbourhood automatically.
- DEM: https://doi.org/10.5270/esa-c5d3d65 — Copernicus GLO-30. Record product version and vertical datum. Derive slope and check DEM against independent elevation samples.
- Land cover: https://esa-worldcover.org/en/data-access — ESA WorldCover; built-up class is a proxy, not direct imperviousness. Use a documented projected CRS and area calculation.
- Drainage: municipal master-plan reference https://data.opencity.in/dataset/0cfe325d-720b-4a62-956a-44195dd1e179/resource/ec7703be-3579-4d8b-be48-8fe022a3a2b7/download/ilide_info_final_swd_master_plan_volume_i_pr_f9d888e32105ffc6c7a5f45b6f1efc0c.pdf ; compare with actual vector stormwater network. OSM waterways are proxies, not necessarily drains.
- NRSC Bhuvan flood mapping: https://bhuvan-app1.nrsc.gov.in/disaster/usrtasks/flood/flood.php?uname=empty — independent vulnerable-area mapping, subject to coverage and date checks.

Network download attempts failed in this runtime (DNS resolution for OpenCity and raw GitHub; OpenCity page returned HTTP 403 through web retrieval). No external geometry or sensor records were downloaded.

## Local workflow
1. Obtain independently documented files; use `data/events_template.csv` and `data/observation_coverage_template.csv`. Never mark a news candidate verified solely to pass the script.
2. Prepare `data/geojson/zones_verified.geojson` with all twelve named zones, real polygon geometries, numeric attributes and `source_url` and `attributes_source` properties. Prepare `data/geojson/reference_boundary.geojson` from an independent documented boundary. Use EPSG:4326 lon/lat. Confirm boundaries represent the intended neighbourhoods, not just a point inside a city. Validate raster alignment, drainage distances, attribute units and source dates separately.
3. From root with backend venv active, run:

```powershell
python scripts/validate_real_inputs.py --zones data/geojson/zones_verified.geojson --reference data/geojson/reference_boundary.geojson --events data/events.csv --coverage data/observation_coverage.csv
```

A pass only establishes local structural checks, not authenticity, representativeness or accuracy. The tool is read-only and does not import or activate any model. Review the output and independently validate the actual GIS sources and attributes before importing. The revised event-labelled training pipeline now preserves reviewed zone geometry and attributes; see REAL_DATA_INTEGRATION_STATUS.md for the required flags. External data acquisition and real-data activation remain unverified. Do not treat structural checks as proof of geographical accuracy.

## Outstanding acceptance
Verified hourly flood events, documented monitored dry intervals, validated real zone polygons and terrain attributes, and real-data training remain incomplete. Keep the synthetic-model notice visible. No real-world skill claim is justified.
