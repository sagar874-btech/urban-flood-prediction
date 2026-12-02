# FloodWatch AI

**GIS-integrated machine learning framework for urban flood-risk estimation and alerts**

A full-stack academic research and software engineering project for Bengaluru, India. FloodWatch AI combines weather information, geospatial layers and an experimental machine learning pipeline to visualize short-term waterlogging risk, monitor rainfall and manage alerts through an interactive web application.

[Live application](https://floodwatch-ai-862w.onrender.com) · [Quick start](START_HERE.md) · [Architecture](docs/architecture.md) · [API documentation](docs/api_documentation.md) · [Research paper](paper/FloodWatchAI_IEEE_paper.pdf)

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white) ![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB) ![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white) ![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white) ![License](https://img.shields.io/badge/License-MIT-blue)

> **Research status:** The active three-hour risk model is trained on synthetic data. It demonstrates the end-to-end prediction pipeline, not validated real-world flood forecasting. A separate retrospective research experiment uses real-source historical flood reports with weak date-level labels. This is not an official emergency warning system. See [release corrections](docs/EXAMINER_CORRECTIONS.md) and [limitations](docs/limitations.md).

## Problem and approach

Urban waterlogging is influenced by rainfall, terrain, drainage and land use. FloodWatch AI brings these information sources together in a map-based interface, with an API for risk estimation, alert management and incident reporting. The project separates experimental predictions from observed, forecast and historical evidence so users can distinguish model output from verified information.

## Key capabilities

| Capability | Implementation |
| --- | --- |
| Interactive GIS map | Zone polygons, risk overlays, rainfall, incidents, wards, flood hotspots and stormwater drainage layers |
| Risk estimation | Experimental three-hour predictions, calibrated probability, 0–100 score and Low / Moderate / High / Severe classes |
| Weather monitoring | Rainfall forecasts and historical charts using Open-Meteo; cached data is identified |
| Alerts and reporting | Weather thresholds and model alerts, duplicate suppression, incident submission and moderation |
| Research dashboard | Model insights and separate held-out historical report experiment |
| Application security | JWT authentication and admin, moderator and citizen roles |
| Data transparency | Source labels, sample-data flags, CSV export and documented limitations |

## System architecture

```mermaid
flowchart LR
    UI[React + TypeScript + Leaflet] -->|REST API| API[FastAPI]
    API --> SVC[Weather, GIS, prediction and alert services]
    SCH[Background scheduler] --> SVC
    SVC --> ML[Feature pipeline and model registry]
    ML --> ART[Versioned model artifacts]
    SVC --> DB[(SQLite or PostgreSQL/PostGIS)]
    SVC --> WX[Open-Meteo]
    SVC -. Optional email .-> SMTP[SMTP]
    UI --> MAP[Map tile provider]
    TRAIN[Training and evaluation scripts] --> ART
    TRAIN --> REP[Evaluation reports]
```

The backend separates API routes, data models, services and machine learning components. Training scripts generate versioned model artifacts and evaluation reports independently of the web interface. See the [architecture guide](docs/architecture.md).

## GIS and research evidence

The repository includes geospatial and historical evidence, processing scripts and generated analysis outputs. These layers provide spatial context; their presence alone does not establish predictive accuracy.

| Drainage network | Ward and flood-hotspot layers |
| --- | --- |
| ![Stormwater drainage network](data/geojson/stormwater_drains_map.png) | ![Ward and hotspot analysis](data/geojson/ward_hotspots_map.png) |
| [Drainage integration](docs/UPLOADED_GIS_RAINFALL_INTEGRATION.md) | [Ward and hotspot validation](docs/WARD_HOTSPOT_INTEGRATION.md) |

| Elevation | Slope |
| --- | --- |
| ![Elevation map](data/terrain/elevation_m_map.png) | ![Slope map](data/terrain/slope_deg_map.png) |
| [Terrain integration](docs/DEM_TERRAIN_INTEGRATION.md) | [Reference GIS validation](docs/REFERENCE_GIS_VALIDATION.md) |

Additional evidence includes land cover, terrain-derived hydrology, historical rainfall and Groundsource flood reports. Consult [dataset sources](docs/dataset_sources.md), [data documentation](data/README.md) and [historical report integration](docs/GROUNDSOURCE_INTEGRATION.md) for provenance and coverage constraints.

## Machine learning and evaluation

### Experimental short-term risk model

- Preprocessing, temporal feature generation, labelling, model training and evaluation are implemented in `backend/app/ml/`.
- Model artifacts are versioned and loaded through a model registry.
- Training, model inspection and model-card generation scripts are included.
- The active artifact remains synthetic-trained. Real hourly training requires verified flood-event intervals and continuous observation coverage.

[Model card](docs/model_card.md) · [Latest evaluation JSON](ml/reports/metrics_latest.json) · [Real-data migration guide](docs/REAL_DATA_UPGRADE.md)

![Experimental model evaluation](ml/reports/evaluation.png)

### Retrospective historical research

A separate experiment analyzes historical flood-report evidence using weak date-level labels. It is not equivalent to a validated three-hour forecast and must not be interpreted as one. The repository contains held-out 2025 predictions and a revised research experiment with a GIS comparator.

[Research methodology](docs/HISTORICAL_REPORT_RESEARCH.md) · [Historical evaluation](ml/historical_reports/evaluation.json) · [Revised evaluation](ml/historical_reports_v2/evaluation.json) · [Research paper](paper/FloodWatchAI_IEEE_paper.pdf)

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, React Router, Leaflet, Recharts, Lucide |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, Alembic, PyJWT, httpx |
| Machine learning | pandas, NumPy, scikit-learn, joblib, Matplotlib; optional XGBoost |
| Data and GIS | SQLite, optional PostgreSQL/PostGIS, GeoJSON, terrain rasters, Open-Meteo, OpenStreetMap-compatible tiles |
| Development and testing | Git, Docker Compose, pytest, Vitest, TypeScript checks, GitHub Actions workflow |

## Run locally

### Windows (PowerShell)

Prerequisites: Git, Python 3.13.5 (the documented tested environment), and Node.js 22.12+ (Node 24 recommended by the project documentation).

```powershell
git clone https://github.com/sagar874-btech/urban-flood-prediction.git
cd urban-flood-prediction
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup_windows.ps1
```

Follow [START_HERE.md](START_HERE.md) for the current release instructions. To start the two services manually after setup, use separate PowerShell terminals from the repository root:

```powershell
# Terminal 1: backend
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

```powershell
# Terminal 2: frontend
cd frontend
npm run dev
```

| Service | Local address |
| --- | --- |
| Frontend | http://localhost:5173 |
| Swagger UI | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |
| Health check | http://localhost:8000/api/v1/health |

### Docker (optional)

```powershell
Copy-Item .env.example .env
# Configure POSTGRES_PASSWORD and SECRET_KEY before starting.
docker compose up --build
```

The documented Docker UI address is `http://localhost:8080`. Docker/PostGIS deployment has not been confirmed by the supplied review. SQLite is the default local database.

### Configuration

Use the checked-in `.env.example` files. Set a strong unique `SECRET_KEY` for production, configure permitted CORS origins and supply SMTP credentials only if email delivery is required. Never commit actual secrets or `.env` files. See [detailed configuration](docs/README_DETAILED.md) and [deployment guide](docs/deployment.md).

## Repository organization

```text
urban-flood-prediction/
├── backend/          # FastAPI, ML pipeline, migrations and tests
├── frontend/         # React application, maps, charts and research pages
├── data/             # GIS layers, weather records and research evidence
├── database/         # Database schema and seed data
├── ml/               # Model artifacts and evaluation reports
├── scripts/          # Setup, training, validation and GIS processing
├── docs/             # Architecture, reproducibility and verification
├── paper/            # IEEE-style research manuscript and figures
├── tests/            # Live smoke test
└── .github/workflows/ # Quality-check workflow
```

## Testing and reproducibility

```powershell
.\scripts\run_checks.ps1
```

Individual checks, in separate terminals or from the appropriate directories:

```powershell
# Backend (activate its virtual environment first)
cd backend
python -m pytest -q
```

```powershell
# Frontend (after installing dependencies)
cd frontend
npm test
npx tsc --noEmit
```

The repository contains an existing [quality workflow](.github/workflows/quality.yml), backend test files, frontend checks and [release verification evidence](docs/release_verification/). A recorded test file is not proof that every current check passes; consult [acceptance criteria](docs/acceptance_checklist.md), [final verification](docs/FINAL_VERIFICATION.md) and the latest workflow runs before reporting results.

## Known limitations and next steps

- Collect independently verified hourly flood-event labels and continuous observation coverage before claiming real-world forecasting performance.
- Distinguish illustrative model zones and terrain inputs from separately integrated real GIS reference layers.
- Verify live browser flows, external services, Docker/PostGIS and SMTP delivery against the current release.
- Integrate official warning feeds and additional notification providers only after validation; SMS is not currently implemented.

## Research manuscript and attribution

The repository includes an [IEEE-style research manuscript](paper/FloodWatchAI_IEEE_paper.pdf), its LaTeX source and a build script. Publication or peer-review acceptance is not asserted here.

The project is distributed under the [MIT license](LICENSE). Weather data attribution: [Open-Meteo](https://open-meteo.com/) (CC BY 4.0). Map data attribution: [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (ODbL). Consult the dataset documentation for other source-specific terms and the [tile usage policy](https://operations.osmfoundation.org/policies/tiles/) before public deployment.

---

**Repository maintained by [Sagar P](https://github.com/sagar874-btech).** See the research manuscript for research authorship and contributions.

For detailed configuration, troubleshooting and previous release notes, see the [original technical README](docs/README_DETAILED.md).
---
## Verified Technical Results
### Experimental Three-Hour Risk Model
**Model:** Histogram Gradient Boosting  
**Data:** Synthetic rainfall and rule-derived event labels  
**Features:** 18  
**Evaluation:** Chronological 60/20/20 split with 26-hour gaps
| Metric | Result |
|---|---:|
| Training samples | 188,712 |
| Validation samples | 62,700 |
| Test samples | 63,012 |
| Accuracy (calculated) | 95.15% |
| Precision | 82.73% |
| Recall | 92.17% |
| F1-score | 87.20% |
| ROC-AUC | 0.9681 |
| Average precision | 0.9362 |
| Brier score | 0.03074 |
The model uses isotonic probability calibration and an
F2-optimized classification threshold of 0.1875.
These results demonstrate experimental pipeline performance
on synthetic data, not validated real-world flood forecasting.
[Evaluation results](ml/reports/metrics_latest.json)
### Historical Research Experiment
A separate retrospective study evaluates date-level flood
report onset using real-source weak labels.
| Metric | Result |
|---|---:|
| Selected model | Weather Logistic Regression |
| Evaluation records | 4,380 |
| ROC-AUC | 0.7139 |
| Average precision | 0.2235 |
| Precision | 23.52% |
| Recall | 35.93% |
| F1-score | 28.43% |
The GIS and weather model variants were also evaluated.
Adding GIS features did not improve average precision over
the selected weather-only model in the reported 2025 results.
The 2025 evaluation period was reused during revision.
Unmatched reports are not verified flood-free observations.
This research model is not used for live alerts.
[Research evaluation](ml/historical_reports_v2/evaluation.json)
### Software Testing and Performance
| Verification | Recorded result |
|---|---:|
| Backend regression tests | 67 passed |
| Test execution time | 8.75 seconds |
| HTTP endpoint check groups | 7 successful |
| Concurrent read requests | 120 successful |
| Median local API latency | 16.39 ms |
| P95 local API latency | 67.69 ms |
| Maximum local API latency | 93.94 ms |
| Diagnostic stress scenarios | 12 |
| GIS/research file hash checks | 8 matched |
These are recorded local verification results, not production
capacity measurements or safety certifications.
Full browser testing, external service reliability,
Docker/PostGIS deployment and independent real-world flood
forecast validation remain subject to further verification.
### Reproducible Evidence
- [Model evaluation](ml/reports/metrics_latest.json)
- [Historical research results](ml/historical_reports_v2/evaluation.json)
- [Backend test results](docs/release_verification/backend_tests.txt)
- [Final verification report](docs/FINAL_VERIFICATION.md)
- [Model card](docs/model_card.md)