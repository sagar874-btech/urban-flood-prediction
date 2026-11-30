# Bengaluru DEM and slope evidence

Both user-supplied AWS Terrain Tiles HGT archives contain 3601 × 3601 big-endian signed elevation samples with no -32768 voids. Their hashes are recorded in `data/terrain/terrain_audit.json`. The earlier SRTMGL1 archives at latitude 17° were rejected. Underlying DEM product/version and vertical datum have not been independently verified; these are not survey-grade elevations.

The two tiles were mosaicked over a buffered bounding box of the supplied 369 December 2025 GBA wards. A bilinear reprojection to EPSG:32643 creates a 30 m grid. Slope is the arctangent of the horizontal gradient (central differences, degrees), not a direct field observation. Ward statistics use pixel centres inside the repaired analysis polygons; all wards have complete valid elevation and slope coverage. Point samples refer to approximate monitoring centroids, not verified neighbourhood boundaries. Display maps clip the colour range, not data values.

Files: `data/terrain/elevation_m.tif`, `slope_deg.tif`, `ward_terrain_statistics.csv`, `monitoring_centroid_terrain.csv`, two PNG maps and the audit JSON. Frontend toggles display mutually exclusive ward mean elevation/slope layers (not the raster itself) with separate legends. The original synthetic model and static feature values are unchanged. This evidence is not flood-risk calibration, ground-truth labels or proof of terrain accuracy; 30 m grids cannot resolve many urban drainage structures.

Reproduce from the root after installing numpy, pandas, geopandas, rasterio, matplotlib and their dependencies:
```
python scripts/process_terrain.py path/to/N12E077.hgt.gz path/to/N13E077.hgt.gz
```

Original archives are retained under `data/terrain/source/`. Remaining blockers: land cover/impervious estimates, independent GIS verification, multi-zone historical weather, precisely timed flood labels and observation coverage, real model training and validation. Verify data licence/attribution before external redistribution.
