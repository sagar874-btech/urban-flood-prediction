# Review corrections and verification

The revised project is an educational prototype, not an official warning system. All active model outputs remain experimental even if an event CSV is supplied. No new observational flood data or official certification has been introduced.

## Verified in the local review environment
- Full three-year synthetic training rerun, 26-hour guard intervals, all distinct F2 operating thresholds, explicit average precision. Active model version `20261126200822`; original paper benchmark version `20261028174647` remains archived under `ml/legacy/` and its artifact is retained.
- 47/47 backend tests passed using an isolated temporary SQLite database. Tests include controlled weather input, freshness and missing-data refusal, authentication, incident approval, provenance persistence, alert cooldown, experimental-notification blocking and a simulated SMTP transport. No messages were sent to an external mailbox. The JUnit result, training log and environment versions are in `docs/evidence/`.
- React TypeScript check passed using supplied dependencies. Browser rendering and Vite production build were not verified.
- The sample-coordinate CSV and plot in `docs/evidence/` are generated from project source. They represent the 12 illustrative zones, not validated inundation, drainage or official boundaries.

## Source changes
- Time-ordered 60/20/20 splits with 26-hour separation of features and target intervals; no zero padding; duplicate-hour rejection and gap-aware rolling windows. Historical event frequency uses only events ending before the modelling period. Current-hour rain and 1-hour rolling sum remain redundant for compatibility with the original 18-input model design; future feature ablation should test removing one.
- Reproducible histogram gradient boosting by default; `--xgboost` is explicit. Real-event ingestion requires a source reference and an asserted verification flag, with exact times required unless explicitly running an exploratory approximate-timing exercise. This is a completeness check, not independent source verification.
- Source/metric consistency for alert rules; direct and subscriber email suppression for experimental alerts; confirmation remains mandatory; stale cache and incomplete weather inputs return unavailable. API prediction provenance persisted in existing JSON storage, and dashboard risk scoped to the selected location.
- Real-data GeoJSON export fixed and tested with controlled fixtures. No real OSM/DEM archive download was run at scale. The original nearest-vertex distance and land-use proxy remain approximations, not field measurements.
- Reporting UI uses average precision terminology, distinguishes experimental status from data kind, and does not present missing forecast sums as zero.

## Reproduce
From the repository root, follow the existing setup instructions. For backend tests, run `cd backend` then `python -m pytest -q`. For a fresh synthetic model, run `python scripts/train_model.py` from the root, then `python scripts/generate_model_card.py`, and restart the backend. For Windows use the documented PowerShell setup. The active serialized model was created with the versions in `docs/evidence/tested-environment.txt`; retrain if dependency versions differ. Never load untrusted joblib files.

## Pending external evidence
Verified, time-stamped flood-event records and adequate observation coverage; independently derived terrain/drainage/land-use layers; live SMTP delivery to a consenting test account; real-data downloads and Docker/PostGIS operation; frontend screenshots; approved project calendar and university similarity/publication evidence. An example event CSV header is provided in `data/events_template.csv`, intentionally with no fabricated rows. Real-world validation and publication cannot be certified by this revision. Review with the project supervisor before use or submission.
