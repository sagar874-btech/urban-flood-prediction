# FloodWatch AI — examiner revision 3

## Windows PowerShell (from extracted urban-flood-prediction)
Use Python 3.13 and Node.js 22.12+ or 24 LTS. Do not overwrite your earlier project/database. Fresh package downloads require internet.

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
.\scripts\setup_windows.ps1
.\RUN_FLOODWATCH.ps1
```

Open http://localhost:5173; research http://localhost:5173/research; API docs http://localhost:8000/docs. Keep both server terminals open. The default research mode disables synthetic inference and sample incident seeding. A missing risk estimate is intentional. Live weather and rainfall rules are not verified flood warnings. To demonstrate the synthetic prototype only, stop the backend, change `DEMO_MODE=false` to `DEMO_MODE=true` in `backend/.env` (development only), restart; never use demo mode for operational decisions. No external notifications from synthetic scores.

Manual backend (after setup): `cd backend; .\.venv\Scripts\python.exe -m alembic upgrade head; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. In another terminal from root: `cd frontend; npm.cmd run dev`.

## Research reproduction (optional; artifacts already included)
```powershell
.\backend\.venv\Scripts\python.exe scripts\check_research_v2.py
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-research.txt -c backend\constraints-tested.txt
.\backend\.venv\Scripts\python.exe scripts\derive_research_features.py
.\backend\.venv\Scripts\python.exe scripts\derive_hydrology.py
.\backend\.venv\Scripts\python.exe scripts\train_research_v2.py
```
Restart backend after regenerating archive scores. Do not select models based on 2025 results; that year was already examined. The original v1 model and synthetic artifact are retained separately.

## Backup (SQLite)
Stop application processes for restore; always restore to a new path. `python scripts/backup_sqlite.py backend/floodwatch.db backups/floodwatch-backup.db` and `python scripts/backup_sqlite.py backups/floodwatch-backup.db backend/floodwatch-restored.db`. Review the restored database before changing DATABASE_URL. Never run migrations against an unbacked-up existing database.

## Release boundaries
See `docs/EXAMINER_CORRECTIONS.md` for all 70 items and `docs/REPORT_REVISION_ADDENDUM.md` for academic documentation. Actual Windows, full frontend build, Vitest, browser, Docker/PostGIS and external services have not been verified. npm lockfile generation was blocked by the offline package cache. This is an academic research prototype, not a production flood warning system.

## Additional verification and screenshots
After starting both services, follow `docs/FINAL_VERIFICATION.md`. Install Playwright and pip-audit into the project venv, then run ` .\scripts\VERIFY_WINDOWS.ps1 ` in a third PowerShell window. Results go to `verification_output/`. The Linux release checks passed locally; Windows/browser tests and online audits remain unverified.
