# Acceptance checklist

Statuses reflect what was **actually executed** in the build sandbox (Python 3.12, Node 22, pandas, scikit-learn, numpy, matplotlib, joblib; **no network, no FastAPI/SQLAlchemy/React/Docker/PostgreSQL**). Anything needing those is NOT VERIFIED. Run `scripts\run_checks.ps1` on your machine to convert these to real results.

| # | Criterion | Status | Evidence / note |
|---|---|---|---|
| 1 | Frontend starts | NOT VERIFIED | 29 files written; `npm install`/`vite` never run. Only a crude bracket-balance scan was done. |
| 2 | Backend starts | NOT VERIFIED | All files pass `compileall`; app never launched (FastAPI absent). |
| 3 | Frontend ↔ backend communication | NOT VERIFIED | Vite proxy + CORS configured; untested. |
| 4 | DB connection & migrations | NOT VERIFIED | `create_all` path and Alembic scaffold written; **no initial Alembic revision committed**. |
| 5 | Sample data loads | NOT VERIFIED | `init_db.py` compiles; never executed. Sample GeoJSON/CSV validated as well-formed (12 features / 500 rows). |
| 6 | Weather integration works | NOT VERIFIED | Endpoints follow public docs; no network to test. |
| 7 | Missing credentials → graceful messages | NOT VERIFIED | Code paths exist (SMTP `skipped`, weather 503 reasons); not executed. |
| 8 | GIS maps render & layer selection | NOT VERIFIED | Leaflet component written; not rendered. |
| 9 | Zones & incidents visualised | NOT VERIFIED | As above. |
| 10 | Prediction requests validate inputs, documented responses | NOT VERIFIED (API) / **PASS** (ML layer) | Model layer rejects missing features (`InsufficientData`) — unit-tested. Pydantic/HTTP validation untested. |
| 11 | ML pipeline trains on a compatible labelled dataset | **PASS** (synthetic only) | Trained end-to-end on synthetic labelled data. Real labelled data: NOT VERIFIED (none available). |
| 12 | Evaluation metrics from actual test results | **PASS** | `ml/reports/metrics_latest.json`; chronological held-out test; `docs/model_card.md` generated from it. |
| 13 | Prediction history persisted | NOT VERIFIED | Persistence code written; DB never run. |
| 14 | Alert rules work; duplicates suppressed | NOT VERIFIED | Logic + test (`test_alert_duplicate_suppression`) written; test needs FastAPI/SQLAlchemy. |
| 15 | Incident creation & retrieval | NOT VERIFIED | Route + tests written, not executed. |
| 16 | CSV exports function | NOT VERIFIED | Endpoints + buttons written, not executed. |
| 17 | API docs accessible | NOT VERIFIED | Provided automatically by FastAPI at `/docs`, `/redoc`; not launched. |
| 18 | Automated tests pass | PARTIAL | 10 unit tests (features/leakage, metrics, calibration, model refusal, GIS, log redaction) **PASS** via a stand-in runner (pytest not installed). API integration tests, password-hash test, vitest: NOT RUN. |
| 19 | No exposed credentials | **PASS** | Regex scan of py/ts/tsx/yml/ps1/sql found no credential literals; `.env.example` files hold placeholders only. |
| 20 | No broken navigation / non-functional primary buttons | NOT VERIFIED | Static check **PASS**: all 8 nav links map to routes whose page files exist. Click-through behaviour untested. |
| 21 | Screenshots of running app | NOT AVAILABLE | App could not be run in the sandbox. |
| 22 | Docker Compose / PostGIS schema | NOT VERIFIED | Authored without a Docker daemon or PostgreSQL. |
| 23 | Real-data pipeline (`build_training_data.py`, `use_real_data.ps1`) | NOT VERIFIED | Needs internet. Label construction, IST→UTC handling, leakage guard for `hist_flood_freq` and the `--data` training path are unit/dry-run **PASS**; downloads (Open-Meteo, Overpass) never executed. |
| 24 | Label logic tests (7) | **PASS** | `backend/tests/test_labels.py` via stand-in runner. |
| 25 | Public features (subscriptions, official advisories, my-location, events export) | NOT VERIFIED | Backend compiles; UI bracket-checked; none executed. Experimental-alert email exclusion is code-level only. |
| 26 | Weather integration | **PASS (user-run)** | User ran `scripts/fetch_weather.py` successfully against live Open-Meteo on their machine (reported 2026-10-30). Backend initially hit `ConnectTimeout`; `HTTP_TIMEOUT_SECONDS` raised. |
| 27 | Install on Python 3.13 (Windows) | **PASS (user-run)** | After loosening pins and dropping psycopg2/GeoAlchemy2 the backend and frontend started on the author's machine; requirements in this ZIP now reflect that. |
| 28 | IEEE paper (`paper/`) | **PASS** | DOCX rendered and inspected page by page; LaTeX compiles with 0 errors against a stand-in class (official `IEEEtran` not available offline). |
