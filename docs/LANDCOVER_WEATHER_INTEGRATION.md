# Land cover and weather upload audit

ESA WorldCover 2021 v200 N12E075 was cropped to the Bengaluru ward extent plus a 0.005-degree buffer. Original raster is not duplicated in the ZIP; source metadata and SHA-256 are in `data/landcover/landcover_audit.json`. Native categorical pixels were counted by centre inclusion for each repaired Dec 2025 ward. All 369 wards have complete raster coverage. Ward pixel fractions approximate area fractions, not measured imperviousness. 2021 land cover is not historical annual land-cover change; use of this feature for years before 2021 could cause temporal leakage. No independently surveyed accuracy check was performed. The display layer is separate from active experimental model inputs.

Source: ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. CC BY 4.0, https://esa-worldcover.org/en/data-access.

The 12 uploaded ERA5-Land-only CSVs have full hourly timestamp coverage but every precipitation value is missing. One redundant identical file, 11 distinct file hashes, shared grid cells. No exact requested-zone mapping was assumed. Originals preserved for temperature/humidity evidence; do not use as complete training data or substitute zero rainfall. Earlier one-grid-point data remains unchanged. See `data/historical_evidence/multi_zone_weather/weather_audit.json`. Corrected ERA5-Seamless download links are provided in manifest and HTML. Precipitation uses coarser ERA5, temperature/humidity ERA5-Land; shared cells are expected. Links not downloaded in this environment. See https://open-meteo.com/en/docs/historical-weather-api.

Still pending: complete multi-zone rainfall, independent GIS reference validation, verified timed flood observations and observed non-flood coverage, real flood-model training/evaluation. Groundsource is date-level report data. Model remains experimental; do not present synthetic metrics as real-world accuracy.

Reproduce land cover: `python scripts/process_landcover.py PATH_TO_ORIGINAL_WORLD_COVER_TIF` with GIS dependencies installed. GeoTIFF cropped without resampling; map is a subsampled display only.
