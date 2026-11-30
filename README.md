
## 🌐 Live Demo

[![Launch FloodWatch AI](https://img.shields.io/badge/Launch-FloodWatch_AI-00897B?style=for-the-badge&logo=render)](https://floodwatch-ai-862w.onrender.com)

- **Live Website:** https://floodwatch-ai-862w.onrender.com
- **Backend API:** https://urban-flood-prediction-1.onrender.com
- **API Documentation:** https://urban-flood-prediction-1.onrender.com/docs

> Academic research prototype. Experimental flood predictions are not validated operational warnings.

> **Historical notes:** the current release is described in START_HERE.md and docs/EXAMINER_CORRECTIONS.md. Older statements about active models or data availability are superseded.

> **Latest consolidated release:** Read [START_HERE.md](START_HERE.md) for Windows execution. The [historical report research experiment](docs/HISTORICAL_REPORT_RESEARCH.md) uses real-source weak date-level labels and is separate from the synthetic 3-hour model. The Research tab displays its held-out results.

> **Master-correction release:** Read [MASTER_CORRECTIONS.md](docs/MASTER_CORRECTIONS.md) first for verified results, setup and remaining acceptance criteria. This supersedes older status notes.

> Real-data migration: see [REAL_DATA_UPGRADE.md](docs/REAL_DATA_UPGRADE.md). Verified flood-event intervals AND continuous observation coverage are required. The active model remains synthetic.

# FLOODWATCH AI — GIS-Integrated ML Framework for Urban Flood Prediction & Alerts

A full-stack university mini-project / portfolio app that estimates **short-term (3 h) waterlogging risk** for zones in **Bengaluru**, shows it on an interactive map, and raises de-duplicated alerts. Architecture is city-agnostic: add zones with `scripts/import_geodata.py`.

> **Read this first — status.** The revised ML pipeline and backend were executed and tested, including offline integration tests with controlled weather and SMTP inputs. The React frontend passed TypeScript checking; interactive rendering and external-service deployment remain unverified. See [`docs/acceptance_checklist.md`](docs/acceptance_checklist.md) for what is PASS vs NOT VERIFIED. The shipped model is trained on **synthetic** data and is a pipeline demonstration, not a validated flood forecaster. This is **not** an official warning system.

## Features
Live map with zone polygons, risk heat, rainfall and incident layers · location search (zone, postal code, coordinates) · per-zone prediction with calibrated probability, 0–100 score, Low/Moderate/High/Severe class and contributing factors · rainfall forecast & history charts · threshold + model alerts with duplicate suppression and source labels · citizen incident reporting with moderation · CSV exports · model-insights page driven by real evaluation output · JWT auth with admin / moderator / citizen roles · every data point labelled Live / Forecast / Model / Experimental / Sample / Cached / Official.

## Architecture
```mermaid
flowchart LR
  subgraph Browser
    UI[React + Vite + Leaflet]
  end
  subgraph Backend[FastAPI]
    API[/REST /api/v1/] --> SVC[Services: weather · GIS · prediction · alerts · notifications]
    SCH[Scheduler] --> SVC
    SVC --> ML[ML: features · registry · predict]
  end
  UI -->|JSON / multipart| API
  SVC -->|SQLAlchemy| DB[(PostgreSQL+PostGIS / SQLite)]
  SVC -->|httpx, cached, retries| OM[(Open-Meteo)]
  ML --> ART[[ml/artifacts *.joblib]]
  TRAIN[train.py] --> ART
  TRAIN --> REP[[ml/reports metrics + plots]]
  UI -->|tiles| OSM[(OSM-compatible tiles)]
  SVC -.optional.-> SMTP[(SMTP)]
```
More detail: [`docs/architecture.md`](docs/architecture.md).

## Tech stack
React 18 · Vite · TypeScript · Tailwind CSS · React Router · Leaflet/react-leaflet · Recharts · Lucide — FastAPI · Pydantic v2 · SQLAlchemy 2 · Alembic · PyJWT · httpx — PostgreSQL 16 + PostGIS (SQLite fallback) — pandas · NumPy · scikit-learn · XGBoost (optional, selected explicitly with --xgboost) · joblib · Matplotlib — Docker Compose · pytest · vitest.

## Folder structure
```
backend/app/{api/v1,core,db,models,schemas,services,ml,tasks}   FastAPI app, ORM, ML pipeline
backend/{migrations,tests}  frontend/src/{pages,components,maps,charts,hooks,api,...}
database/{schema.sql,seed.sql}  data/{geojson,sample}  ml/{artifacts,reports}
scripts/  docs/  tests/  docker-compose.yml  Makefile
```

## Prerequisites
Windows 10/11 · Python 3.13.5 recommended for tested constraints (add to PATH) · Node.js 22.12+ (Node 24 recommended) · Git · optional: Docker Desktop, PostgreSQL 16 with PostGIS.

## Mode B — manual install (Windows PowerShell)
```powershell
git clone <your-repo-url> urban-flood-prediction; cd urban-flood-prediction
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup_windows.ps1        # venv, deps, .env files, model (if missing), DB, npm install
# terminal 1
cd backend; .\.venv\Scripts\Activate.ps1; uvicorn app.main:app --reload --port 8000
# terminal 2
cd frontend; npm run dev           # http://localhost:5173   |   API docs: http://localhost:8000/docs (ReDoc: /redoc)
```
Manual equivalents: `python -m venv backend\.venv`, `pip install -r backend\requirements.txt`, `copy backend\.env.example backend\.env`, `python scripts\train_model.py`, `cd backend; python -m app.db.init_db`, `cd frontend; npm install`.

## Mode A — Docker
```powershell
copy .env.example .env        # set POSTGRES_PASSWORD and SECRET_KEY
docker compose up --build     # UI http://localhost:8080 · API http://localhost:8000/docs
Invoke-RestMethod http://localhost:8000/api/v1/health
```

## Database setup
Default is **SQLite** (`DATABASE_URL=sqlite:///./floodwatch.db`) — nothing to install. For PostgreSQL/PostGIS set `DATABASE_URL=postgresql+psycopg2://floodwatch:PASSWORD@localhost:5432/floodwatch`, run `python -m app.db.init_db`, then `psql "$env:DATABASE_URL" -f database/schema.sql` to add native geometry columns and GiST indexes. Versioned Alembic revisions are included. Stop the backend, back up the database, then use `python scripts/migrate_db.py --adopt-legacy` from the repository root (see master corrections guide). PostgreSQL/PostGIS deployment remains unverified.
Seeding is automatic and every sample row is flagged `is_sample`. Set `ADMIN_EMAIL` + `ADMIN_PASSWORD` in `.env` to create the first admin (moderators: change a user's role in the DB).

## API configuration
All settings are environment variables (see table below and `backend/.env.example`). Open-Meteo needs no key for non-commercial use; set `OPEN_METEO_API_KEY` only for a commercial plan. Check it: `python scripts\fetch_weather.py 12.9716 77.5946`. Without SMTP credentials, email alerts are logged as `skipped` — everything else works.

| Variable | Purpose | Default |
|---|---|---|
| `APP_ENV` | `production` refuses the default secret | development |
| `SECRET_KEY` | JWT signing key — **set a long random value** | dev-only-insecure-key |
| `DATABASE_URL` | SQLAlchemy URL | sqlite:///./floodwatch.db |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | localhost:5173 |
| `OPEN_METEO_BASE_URL` / `OPEN_METEO_ARCHIVE_URL` / `OPEN_METEO_API_KEY` | Weather provider | public endpoints / empty |
| `HTTP_TIMEOUT_SECONDS`, `WEATHER_CACHE_SECONDS` | Provider timeout and cache TTL | 10, 600 |
| `SCHEDULER_ENABLED`, `REFRESH_INTERVAL_MINUTES` | Background refresh | true, 30 |
| `ALERT_COOLDOWN_HOURS` | Duplicate-alert suppression window | 6 |
| `DEFAULT_LAT`, `DEFAULT_LON` | Dashboard default point | Bengaluru centre |
| `UPLOAD_DIR`, `MAX_UPLOAD_MB` | Incident photos | ./uploads, 5 |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Optional first admin | empty |
| `SMTP_HOST/PORT/USER/PASSWORD/FROM` | Optional email alerts | empty |
| `SMS_PROVIDER_URL`, `SMS_PROVIDER_TOKEN` | Reserved for an SMS provider — **not implemented** | empty |
| `POSTGRES_PASSWORD` | Docker Compose DB password | required |
| `VITE_API_BASE`, `VITE_TILE_URL`, `VITE_TILE_ATTRIBUTION` | Frontend API base / tile provider | /api/v1, OSM |

**Tiles:** the default public OpenStreetMap server is for light/development use — see the [tile usage policy](https://operations.osmfoundation.org/policies/tiles/) and set `VITE_TILE_URL` to a provider you may use in production.

## Model training
```powershell
python scripts\train_model.py                        # synthetic data, clearly labelled experimental
python scripts\train_model.py --data labeled.csv     # real labelled hourly data (schema: data/README.md)
python scripts\generate_model_card.py                # refresh docs/model_card.md from the new metrics
```
Outputs: `ml/artifacts/flood_model_<version>.joblib`, `ml/reports/metrics_latest.json`, `ml/reports/evaluation.png`. Restart the API after retraining. Training refuses to proceed if any split has fewer than 20 examples of either class. The active artifact is experimental. The PR metric is average precision.

## Real data & going public
- **Train on real data:** [`docs/real_data_guide.md`](docs/real_data_guide.md) — `.\scripts\use_real_data.ps1 -Events data\events.csv -Coverage data\observation_coverage.csv` downloads real rainfall (Open-Meteo), elevation (Copernicus DEM) and OSM drainage/land-use, labels your real flood events, trains, and loads real zone attributes.
- **Public features:** "My location" check, email alert subscriptions (double opt-in, unsubscribe links), emergency contacts, admin-published official advisories (source link required), installable web-app manifest, incident → training-events export.
- **Deploy:** [`docs/deployment.md`](docs/deployment.md).

## Datasets
See [`docs/dataset_sources.md`](docs/dataset_sources.md) for recommended open sources and what must be recorded for each. Import polygons with `scripts\import_geodata.py`.

## Testing
```powershell
.\scripts\run_checks.ps1                 # compile, pytest, tsc, vitest, live smoke test (prints PASS/FAIL/SKIPPED)
cd backend; python -m pytest -q          # API tests auto-skip if FastAPI isn't installed
cd frontend; npm test; npx tsc --noEmit
python tests\test_smoke_live.py          # against a running API
```

## Troubleshooting
| Symptom | Fix |
|---|---|
| `python`/`node` not recognised | Reinstall with "Add to PATH"; reopen PowerShell |
| Script blocked | `Set-ExecutionPolicy -Scope Process Bypass` |
| Port 8000/5173 in use | `netstat -ano | findstr :8000` then `taskkill /PID <id> /F`, or pass `--port` |
| `ModuleNotFoundError` | Activate the venv; reinstall `requirements.txt` |
| `pip` fails with "Failed to build" (psycopg2, scikit-learn, ...) | `python -m pip install --upgrade pip` then `python -m pip install --only-binary=:all: -r requirements.txt`. The PostgreSQL driver and XGBoost are optional: `requirements-optional.txt`. Python 3.12 has the widest wheel support |
| Weather `ConnectTimeout` | Slow first connection: raise `HTTP_TIMEOUT_SECONDS` (default 30) and retry |
| Model load error after upgrading packages | Run `python scripts\check_model.py`; repair dependencies or explicitly choose retraining; restart the API |
| `SECRET_KEY must be set` | You set `APP_ENV=production` — provide a real key |
| `UNAVAILABLE` / weather 503 | No internet, Open-Meteo down, or HTTP 429 rate limit — retry later; stale cache is served and marked |
| Prediction 503 `no_static_data` | Point is >5 km from any location with terrain attributes — import geodata |
| Prediction 503 `model_unavailable` | Run `python scripts\check_model.py` and resolve its diagnostic; do not replace a real model with a synthetic one unintentionally |
| CORS error in browser | Add the frontend origin to `CORS_ORIGINS` |
| DB connection refused | Check `DATABASE_URL`, PostgreSQL running, or fall back to SQLite |
| Map is blank/grey | Tile server blocked or offline — check network and `VITE_TILE_URL` |

## Known limitations
Synthetic-trained model · illustrative zones and terrain values · no official-warning feed · no SMS provider · multi-host coordination unverified · frontend browser rendering, Docker/PostGIS deployment, live SMTP and bulk weather/GIS downloads unverified in this review. Full list: [`docs/limitations.md`](docs/limitations.md).

## Future enhancements
Real labelled flood data (BBMP/KSNDMC/news-verified events) · DEM/drainage/land-use derived features · IMD/CAP warning ingestion · SMS/WhatsApp provider · per-ward polygons · prediction-vs-observation tracking · distributed rate limiting and scheduling verification · SSE live updates · multi-city selector.

## Research paper
`paper/` holds the IEEE conference paper (Word, PDF, LaTeX source for Overleaf) and the script that rebuilds it from the real evaluation report (`python paper\build_paper.py`; needs python-docx, Pillow, pdflatex and pdftocairo).

## Licence & attribution
MIT (see `LICENSE`). Weather data © Open-Meteo.com (CC BY 4.0). Map data © OpenStreetMap contributors (ODbL). UI inspired by the Nymble / TinyFish event pages; no branding or content is reused.

## Alert upgrade
See [alert system upgrade](docs/ALERT_SYSTEM_UPGRADE.md) for independent weather rules, scheduler status, local settings, tests and limitations.

### Uploaded real drainage network and rainfall data
See [integration notes](docs/UPLOADED_GIS_RAINFALL_INTEGRATION.md). On Live Map, enable **Stormwater drains**. Historical network and rainfall data do not establish real flood prediction skill.

## Ward and hotspot spatial reference layers
See [GIS integration and validation](docs/WARD_HOTSPOT_INTEGRATION.md). The Live Map includes optional GBA ward and mapped flood-location layers. These are independent of illustrative model zones and do not validate the synthetic classifier.

### Historical Groundsource evidence
The supplied date-level report inventory and retrospective ward analysis are documented in [GROUNDSOURCE_INTEGRATION.md](docs/GROUNDSOURCE_INTEGRATION.md). The optional map layer displays report counts, not flood risk. It does not change the synthetic model.

See [DEM and terrain integration](docs/DEM_TERRAIN_INTEGRATION.md) for the actual elevation and slope evidence and its limitations.
