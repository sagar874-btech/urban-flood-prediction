> Updated strict workflow: [REAL_DATA_UPGRADE.md](REAL_DATA_UPGRADE.md). The instructions below predate mandatory observation coverage; do not infer negatives from missing reports.

# Training on real data

## What is real, and what you must supply
| Input | Source | Automatic? |
|---|---|---|
| Hourly rainfall, humidity, temperature (10 years) | Open-Meteo archive (reanalysis) | Yes |
| Elevation, slope | Open-Meteo elevation API (Copernicus DEM, ~90 m) | Yes |
| Distance to nearest waterway/lake; built-up share | OpenStreetMap via Overpass | Yes (approximations: nearest vertex; land-use polygons, not buildings) |
| **Flood labels** | **You** — a CSV of real events | No |

No script can know when Bengaluru flooded. A flood-risk model is only as real as its event list.

## 1. Build an events file
Copy `data/events_template.csv` to `data/events.csv`. One row per zone per event:

| column | meaning |
|---|---|
| `date` | `YYYY-MM-DD` (India date) |
| `area` | One of the 12 zone names exactly: Bellandur, Varthur, Silk Board, Mahadevapura, Koramangala, HSR Layout, Marathahalli, Hebbal, Yelahanka, KR Puram, Whitefield, Jayanagar |
| `start_hour`, `end_hour` | IST 0–24, required for primary evaluation. Date-only timing is accepted only with the explicit exploratory `--allow-approximate-events` flag. |
| `severity`, `source_url`, `verified` | `source_url` and `verified=true` required for ingestion; severity is descriptive. The validator checks completeness, not the truth of an external source. |

Where to collect events: BBMP/KSNDMC reports, major-newspaper flood coverage (cite the URL), official disaster-management bulletins, and **this app's own incident reports** — as admin/moderator, validate reports on the Incidents page, then use **Export events CSV**.
Aim for **many events across several monsoon seasons**. Training refuses to run with fewer than 20 examples of either class in any split. Unreported floods are provisional negatives, not verified dry observations. Evaluation requires independent event coverage. No real-flood dataset ships with this project.

## 2. Run the pipeline (internet required)
```powershell
.\scripts\use_real_data.ps1 -Events data\events.csv
```
This chains: `build_training_data.py` → `train_model.py --data data\processed\training_data.csv` → `import_geodata.py ... --update --real` → model card regeneration. Downloads are cached in `data\raw\`, so re-runs are quick. Then **restart the backend**.
First run is slow (12 zones × 10 years + Overpass queries). If Open-Meteo or Overpass returns 429/5xx the script backs off and retries; if it gives up, wait an hour and re-run — cached files are reused.

## 3. No events yet?
`.\scripts\use_real_data.ps1` trains a **heavy-rain nowcast** (rain ≥ 30 mm in the next 3 h, adjustable with `-RainThreshold3h`). It uses real rainfall but is **not a flood model**; the UI, API and model card all say so. Use it as an interim step, not as a flood warning.

## 4. Check the result before trusting it
- Open **Model Insights**: look at recall, miss rate, per-zone results and the label kind.
- Compare average precision with the 1-feature rain baseline in the comparison table. If the full model barely beats it, the extra features add little.
- Reanalysis rainfall under-represents local cloudbursts — real recall may be lower than on synthetic data.
- Retrain whenever you add events. Never evaluate on events used for training.

## Leakage safeguards built in
Chronological split with 26 h gaps · features use only past data · `hist_flood_freq` uses only events ending before the start of the entire modelling period · calibration and threshold fitted on validation only.
