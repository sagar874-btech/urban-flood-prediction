> **Current datasets:** see data/research_provenance.json and docs/EXAMINER_CORRECTIONS.md. The table of recommended sources below records an earlier development phase.

# Dataset sources

For **every** dataset you add, record: source URL, licence, spatial/temporal resolution, acquisition date, CRS, and preprocessing. Licences below are summaries from memory — **verify each on the provider's page before use or redistribution.**

## In use
| Dataset | Use | Licence / terms | Notes |
|---|---|---|---|
| Open-Meteo forecast API | Current, hourly and forecast rainfall, humidity, temperature, wind | CC BY 4.0; free tier non-commercial; attribution required | "Past" hours are model analysis, not gauges. Not verified against the live service from the build sandbox. |
| Open-Meteo archive API | Daily rainfall history (reanalysis) | as above | ERA5-family reanalysis; coarse resolution (~10–25 km) |
| OpenStreetMap tiles | Basemap | ODbL data; public tile server has a usage policy | Configure `VITE_TILE_URL` for production |
| `data/geojson/sample_zones.geojson` | 12 demo zones | project sample | **Illustrative values, not survey data** |
| `ml/synthetic.py` | Training data when none real exists | n/a | **Simulated** rainfall and rule-derived labels |

## Recommended real sources to import (not bundled)
| Need | Candidates | Preprocessing hint |
|---|---|---|
| Elevation / slope | NASA SRTM, Copernicus DEM GLO-30 | Sample at zone centroid/mean; slope via gradient on projected CRS (e.g. EPSG:32643) |
| Drainage / rivers / lakes | OpenStreetMap waterways, Karnataka/BBMP stormwater drain maps if obtainable | Distance via projected CRS |
| Land use / impervious | ESA WorldCover, Copernicus Global Land Cover, OSM landuse/buildings | Built-up area share is an urbanisation proxy, not impervious percentage |
| Ward / admin boundaries | BBMP ward map (check open-data portals), OSM admin boundaries | Reproject to EPSG:4326; validate geometries |
| Historical flood events | BBMP/KSNDMC reports, verified news, citizen-reported archives | Keep source URL + date per event; mark verification level |
| Gauge rainfall | KSNDMC telemetric rain gauges, IMD | Needed to replace analysis-based rainfall |
| Official warnings | IMD / NDMA CAP feeds | Not integrated |

## Leakage warning
`hist_flood_freq` must be computed only from events **before** the training window.
