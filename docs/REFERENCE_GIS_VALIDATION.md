> **Historical integration note:** corrected weather files have since been acquired; see EXAMINER_CORRECTIONS.md for current remaining limitations.

# GIS reference comparison

## Data and method
User supplied two Copernicus DSM COG 30 m tiles N12E077 and N13E077 and a 369-placemark GBA ward KML. The source files' SHA-256 hashes are recorded in `data/reference_validation/reference_audit.json`. The original KML is included; the large original DEM files are not duplicated in the project ZIP. The cropped, aligned reference elevation raster is included. Reproduce with `python scripts/compare_reference_gis.py --south <southern-tif> --north <northern-tif> --kml <reference-kml>` from the project root (requires numpy, pandas, shapely, pyproj, rasterio, geopandas, matplotlib).

Both reference DEM tiles were mosaicked in EPSG:4326 and bilinearly resampled to the existing 30 m EPSG:32643 DEM grid. Pixel-center ward masks define the comparison area. The difference is Copernicus minus existing DEM. No vertical datum correction is performed because the underlying AWS HGT product lineage and datum have not been independently established. These are product differences, not ground-truth errors. The reference is a surface model and source products may share inputs.

## DEM results
796,912 valid paired ward-area pixels, 100% coverage. Mean signed difference -0.865 m; mean absolute difference 2.250 m; RMSE of differences 2.934 m; median -0.912 m; 95th percentile absolute difference 5.679 m; correlation 0.995566. These describe raster agreement, not positional or surveyed elevation accuracy. The comparison does not independently validate the derived slope, drainage, land-cover or hotspot datasets.

## Ward results
369 unique matching (corporation, ward_id) keys. Nine reference placemarks contained invalid input polygons; their polygon parts were repaired for the analysis, retaining the original KML. 361 wards have IoU >=0.99; 8 fall below 0.99; 12 names differ after case-folding and whitespace trimming. The North IDs 1 and 3 have zero same-ID overlap but perfectly match each other's polygons, indicating a numbering/attribution difference. Other differences affect South IDs 56, 60, 65, 66 and Central IDs 15, 16. All 12 monitoring points match a unique reference ward, 11 retain the same corporation and ward ID. Yelahanka changes from North 1 Raja Kempegowda ward to North 3 Yelahanka Old Town. The current source ward layers and derived historical joins remain unchanged pending confirmation of authoritative boundary vintage/identifiers. The KML and original GeoJSON may originate from the same administrative dataset or different revisions; agreement is not proof of independent accuracy.

## Remaining work
Corrected multi-zone weather CSVs containing numeric precipitation are still needed. Verified timed flood and dry-observation coverage is missing. Date-level Groundsource reports cannot establish three-hour prediction labels. Active experimental ML model and frontend application code are unchanged. Independent surveyed control points and authoritative boundary reconciliation remain outstanding.

## Revision 3 update
See `GAZETTE_WARD_RECONCILIATION.md` for government amendments explaining the eight discrepancies. Retain the existing December ward numbering; exact spatial authority remains unverified. Twelve corrected weather files have now been acquired and checked; original requested-point assignments remain unknown.
