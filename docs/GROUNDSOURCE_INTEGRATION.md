# Historical flood report evidence (Groundsource)

The user supplied the Bengaluru subset of Groundsource (source catalogue https://zenodo.org/records/18647054). The original extracted CSV is retained under `data/historical_evidence/groundsource/`. Its completeness relative to the global Parquet file cannot be independently verified. Original source IDs and geometries are preserved; these represent report polygons, not unique physical floods or directly observed inundation extents. Verify source attribution/licence before external redistribution.

## Method and findings
- 6,007 unique, complete, valid polygon/multipolygon rows with ordered dates. 5,476 have positive-area intersection (>0.01 m²) with the supplied repaired GBA ward polygons, calculated in UTM 43N. 531 excluded. 94,596 report/ward intersections; all 369 wards represented. Twelve tiny or boundary-only intersections excluded. Intersection totals are sums across wards, whose earlier QA found no material overlap; they are not surveyed inundated area.
- 632 unique reported start dates, 870 distinct dates across inclusive reported intervals, of which 775 have a complete 24-hour weather calendar day; 574 start dates have complete weather. Weather is from one Open-Meteo grid point, converted to IST; the source date timezone is not established, so comparisons are exploratory. The 2025 boundaries are applied retrospectively, not historical ward boundaries. No unreported date has been marked as flood-free.
- All 12 monitoring centroids' corresponding wards have historical report intersections. Ward extent is not the same as an illustrative neighbourhood model zone. Counts are not incidence, flood frequency, probability or ground truth. Multiple records may refer to one physical event. Counts may be influenced by reporting bias and large report geometries.
- `city_intersecting_reports.csv` retains original polygon WKT; it is a filtered inventory, not clipped geometry. `report_ward_intersections.csv` contains positive overlaps and area fractions; `ward_report_summary.csv`, `monitoring_centroid_ward_reports.csv`, `city_reports_by_start_year.csv`, `reported_dates_weather_comparison.csv` and `groundsource_audit.json` provide reproducible exploratory evidence. `groundsource_ward_report_map.png` is a report-ready count map, not a risk map.
- An optional historical report count layer is separate from the experimental ML output and current incident overlays. Browser rendering is not established. Do not use this layer for emergency decisions.

## Reproduce
Install pandas, numpy, shapely>=2.1, pyproj, matplotlib. From the root:
```
python scripts/process_groundsource.py --input data/historical_evidence/groundsource/bengaluru_flood_events_original.csv
```

## Remaining blockers
No precisely timed flood onset/cessation or continuous observation coverage was supplied. Groundsource date intervals are not a valid hourly event table for three-hour prediction. No real event model has been trained or activated. Independent geographical accuracy checks, DEM/slope and land-cover layers, multi-zone weather and real model validation remain outstanding. The existing sample model and feature values are unchanged.

## Verification
61 backend regression tests passed; TypeScript `--noEmit` passed with the supplied cached node_modules (not a fresh install or audit). Output cross-checks confirmed unique report/ward pairs, positive intersections, totals consistent across the report and ward tables, 12 centroid crosswalk rows and 775 complete daily weather matches. Browser rendering and real-world predictive accuracy were not tested.
