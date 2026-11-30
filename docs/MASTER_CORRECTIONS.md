# Master technical corrections — verification and handover

This document supersedes older implementation-status statements in the archived documentation and IEEE paper. FloodWatch AI is an educational research prototype, not an official or operational flood-warning service. The original project archive is unchanged.

## Implemented and checked

- Model compatibility preflight loads the active artifact and runs inference on training feature medians; schema, threshold, path and checksum checks, actionable diagnostics, stable estimator imports and recorded core Python dependency constraints. Setup asks before training a synthetic replacement. Only load trusted project artifacts: joblib deserialization is not a security sandbox.
- Model Insights uses active artifact metadata; training publishes a versioned bundle and pointer. Real-data staging validates the model before activation. Database import and model activation are separate operations; stop the application and back up both before changing them.
- Weather monitoring is independent of model availability and terrain availability; incomplete or stale observations cannot create or clear weather warnings. Alert observation age is separate from acknowledgement/update time. Expired advisories cannot be reactivated; new official advisories require validity times, original reference and approved source host plus administrator attestation. Source-host checking does not independently verify advisory content.
- Persistent notification jobs, bounded backoff, recipient rate limiting, cancellation for stale/expired alerts and unsubscribed recipients, experimental-email blocking and separate queue worker. Unique delivery job keys and single-host process locks reduce duplication. SMTP acceptance is not proof of inbox receipt; crash ambiguity means exactly-once delivery is not guaranteed. Multi-host locking and worker recovery need deployment tests.
- Pending photos require authorized access; images are decoded, bounded and re-encoded to remove metadata. Approved citizen reports export as candidate observations, not invented exact event durations or verified labels.
- Session revocation, DB-backed rate-limit counters, security headers, secret generation, and sessionStorage rather than persistent localStorage. This is not a full production security audit or HttpOnly-cookie implementation.
- Alembic baseline and additive revisions; checked legacy adoption and SQLite backup. Disposable SQLite creation, downgrade and re-upgrade passed. Stop all processes and back up data before migrating. PostgreSQL/PostGIS, Docker and restoration of a production backup remain unverified.
- Prefer verified polygon containment, otherwise label nearest-zone approximation and its distance. Strict GIS import validates rows; no sample coordinates or terrain values are presented as newly measured data.
- Updated frontend dependency manifest in response to the reported audit; offline TypeScript check passed with available packages, not the exact new manifest. Registry access was unavailable, so no verified package-lock, npm audit, production build or browser E2E result is claimed. Do not expose the app publicly before verification.

## Actual verification in this release

See `master_correction_tests.txt` for final logs. Backend: 59 passing tests. Model preflight passed with version 20261126200822 (synthetic). SQLite migrations passed through revision 0003, including adoption of a disposable legacy database. Offline TypeScript check exited 0. Linux Python 3.13.5 core dependency constraints are supplied, not a complete Windows lock or security audit. Fresh Windows setup remains to be tested.

## Research addendum for report

The deployed model remains the earlier three-year synthetic benchmark, not a validated real-data flood model. A distinct one-year supplemental synthetic experiment was executed using a fixed histogram-gradient-boosting learner; results in `ml/reports/research_evaluation_synthetic.json` must not replace the active-model results. Chronological test recall 88.57%, precision 74.70%, average precision 0.89535. Weather/calendar-only ablation (excluding GIS and duplicate 1-hour rainfall feature): recall 88.48%, precision 71.34%, AP 0.87318. Earlier temporal split AP 0.92392. Three spatial group holdout AP values 0.89787, 0.88526, 0.82713. Day-block bootstrap (100 replicates) recall interval 0.83377–0.92814, precision interval 0.64178–0.81989. These quantify simulated-data behaviour only. Positive zone-hours are not independent flood episodes. False-positive zone-hours/day are not notifications/day. Communication bands are not physical depth or validated impact severity. Model decision threshold, communication bands and alert rules have distinct purposes.

For real training, obtain verified event intervals AND known observation coverage across multiple seasons and zones. The pipeline refuses to assume unreported hours are dry. See `REAL_DATA_UPGRADE.md` and run `scripts/use_real_data.ps1` with the event and coverage files. `-HeavyRainOnly` explicitly chooses a different target, not flood prediction. Real GIS downloads and event-based lead time remain unverified. Actual observed flood labels, validated boundaries, drainage and imperviousness, official feed authorization, calibrated impact thresholds and real event evaluation are external research dependencies.

## Acceptance items still outstanding

- Actual real-world dataset and measured model performance, verified GIS layers and genuine event-based warning lead times; operational drift monitoring and validated alert thresholds.
- Fresh Windows install and dependency audit/lockfile, Python transitive security audit, frontend build and unit tests under the exact declared dependencies, browser E2E and accessibility/mobile checks, genuine report screenshots.
- Live external weather requests and actual SMTP inbox delivery, official feed integration, subscription preference updates, production authentication/security review.
- Multi-host scheduler and notification coordination, PostgreSQL/PostGIS/Docker integration, load tests, backup restoration and production failure recovery.
- Formal Word report and IEEE paper revision using the actual verified results; no screenshots, certificates, dates or real-world metrics fabricated.

## Local verification on Windows

Extract into a NEW folder. Do not overwrite existing databases, .env or trained models. Use Python 3.13.5 for the supplied tested constraints and Node >=22.12 (Node 24 supported). From repository root:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup_windows.ps1
.\backend\.venv\Scripts\python.exe scripts\check_model.py
```

Setup generates environment files, checks the artifact, migrates/seeds the database, installs frontend packages, runs build/tests and audits. Treat audit findings as blockers for public deployment. In two separate terminals from the root:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --port 8000
```

```powershell
cd frontend
npm run dev
```

Health: http://localhost:8000/api/v1/health ; interface: http://localhost:5173 . To check the exact frontend dependency tree, run `npm audit`, `npm audit --omit=dev`, `npm run build`, and `npm test` from frontend; retain the locally generated lockfile. Keep the app local until reviewed. Configure SMTP and admin credentials only in private environment files. Use only consented test subscribers and label test advisories clearly.
