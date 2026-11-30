# GBA ward and flood-vulnerability spatial evidence

## Source and scope
- Supplied NOTF GeoJSON, internal metadata `gba-369-wards-december-2025.kml`, converted 2026-01-18. Catalogue: https://github.com/urbanmorph/notf ; 369-ward delimitation context: https://data.opencity.in/dataset/gba-wards-delimitation-2025 . Source metadata and catalogue agree on ward count; independent coordinate-by-coordinate comparison with official boundaries has not been performed.
- Supplied KSRSAC/OpenCity flood-prone, low-lying and flood-vulnerable KML files: https://data.opencity.in/dataset/flooding-locations-in-bengaluru-urban . Source files and SHA-256 hashes retained. This is a spatial inventory, not a time series of flood occurrences. Verify dataset licensing and exact source provenance before public redistribution.

## GIS processing and findings
- 369 unique corporation/ward-ID combinations across five corporations. Eight original polygons invalid (self-intersections); four GeometryCollections normalised into polygonal geometry. All 369 derived geometries valid. Shapely make_valid and union of polygon components used; original files retained. All 369 simplified display geometries also individually valid. No positive-area overlap pair above 0.01 m² in the unsimplified analysis layer (UTM 43N). This does not prove independent boundary accuracy or absence of gaps.
- Input 399 hotspot records (70 flood prone, 129 low lying, 200 flood vulnerable). Low-lying record OBJECTID 83, KARAMCHAND LAYOUT NEAR KARIYANNA PALYA, has NaN coordinates and is excluded from analysis and display. 398 usable records, 391 exact distinct coordinate pairs across categories; duplicates across inventories are retained, not counted as independent events. 396 records match a unique ward, two vulnerable locations outside the supplied ward geometry. These are retained with no ward assignment. Older source ward numbers and 2025 ward IDs are not interchangeable.
- All 12 original approximate model centroids matched a unique ward. This is a spatial crosswalk, not evidence that neighbourhoods and wards have the same extent. No model features, original sample zones, training artifacts or alert thresholds changed. Do not assign historical events to 2025 boundaries without accounting for boundary vintage.
- Ward polygons and mapped hotspots are independent optional layers in Live Map; not ML risk zones or live reports. The display ward layer is individually topology-preserving simplified; use the unsimplified copy for spatial analysis. Source metadata retained. Flood hotspot counts are inventory counts, not observed incidence, risk probabilities or flood frequency.

## Reproduction
From project root, install shapely>=2, pyproj and matplotlib in the analysis environment. Run:
```
python scripts/process_ward_hotspots.py --wards data/geojson/source_wards_hotspots/wards.geojson --prone data/geojson/source_wards_hotspots/prone.kml --low data/geojson/source_wards_hotspots/low.kml --vulnerable data/geojson/source_wards_hotspots/vulnerable.kml
```
Outputs: `gba_wards_2025_analysis.geojson`, `flood_hotspots.geojson`, `hotspot_ward_matches.csv`, `ward_hotspot_summary.csv`, `sample_centroid_ward_matches.csv`, `ward_hotspot_validation.json`, `ward_hotspots_map.png`; separate frontend GeoJSON layers in `frontend/public/gis`.

## Verification and limits
Backend regression: 61 passed. TypeScript: passed with previously cached dependencies (not a fresh installation or security audit). Browser rendering not tested. Original model remains synthetic. Missing: dated flood onset/cessation and monitored negative coverage, independent official GIS accuracy checks, DEM and land-cover layers, zone-level weather series, and real-event training/evaluation. The supplied hotspot inventory is useful for exploratory spatial comparisons, not independent time-specific model evaluation. No negative flood labels are inferred from absence of hotspots.
