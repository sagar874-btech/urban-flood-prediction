# Data directory

| Path | Contents | Status |
|---|---|---|
| `geojson/sample_zones.geojson` | 12 illustrative Bengaluru zones (3 km squares, invented terrain/land-use attributes) | **SAMPLE — not survey data** |
| `sample/synthetic_training_sample.csv` | 500 rows showing the labelled-CSV schema accepted by `scripts/train_model.py --data` | **SYNTHETIC** |

`data/raw/` and `data/processed/` are created on demand by your own import/preprocessing steps; keep downloaded datasets there (git-ignored if large).

## Training CSV schema (real data)
`time` (hourly, ISO-8601), `zone_id`, `precip_mm`, `humidity`, `temp_c`, `elevation_m`, `slope_deg`, `drain_dist_km`, `impervious_pct`, `hist_flood_freq`, `flood_next_3h` (0/1: flood/waterlogging event in the following 3 hours). One row per zone per hour. `hist_flood_freq` must be computed from events **before** the training period to avoid leakage.

## Importing zones
`python scripts/import_geodata.py my_zones.geojson --source "BBMP ward boundaries 2023" --license "<verified licence>" --real`
Record each dataset's source, licence, resolution, date, CRS and preprocessing in `docs/dataset_sources.md`.

## Reference GIS comparison
`reference_validation/` contains a cropped Copernicus elevation reference, raw elevation differences, ward and monitoring comparison CSVs, the supplied reference ward KML, and audit metadata. See `docs/REFERENCE_GIS_VALIDATION.md`. Existing operational layers and model are unchanged; comparison is not survey validation.
