# Examiner correction register — revision 3

This register maps the 70 findings from the preceding examiner review to actual changes or unresolved requirements. **Corrected** means the stated local implementation or documentation change was made, not that the entire system is operationally validated. **Partial** means meaningful mitigation or additional evidence exists but the original requirement is not fully satisfied. **Open** means evidence or work is still missing. No new verified hourly labels or independent test period were supplied. The 2025 evaluation is reused and cannot count as a fresh blind test.

| No. | Finding | Status | Evidence / remaining action |
|---:|---|---|---|
| 1 | Synthetic active model | Partial | DEMO_MODE=false default; inference refused unless demo enabled; real hourly model still absent. |
| 2 | Low real-source performance | Partial | Eight candidates, F2 operating threshold; reused recall 35.93%; not adequate for safety. |
| 3 | Safety-oriented threshold | Partial | F2 on 2024 validation, 2023 rolling scores; no approved operational threshold. |
| 4 | Identical spatial scores | Partial | GIS comparator gives 12 distinct scores/day; best weather model remains regional. |
| 5 | No GIS predictive gain | Partial | New GIS-only and GIS+weather ablations; honest negative result. |
| 6 | Hourly flood labels | Open | KSNDMC timestamps and observation coverage required. |
| 7 | Weather request mapping | Partial | Verified file checksums and request mapping template; original request-to-file identity unknown. |
| 8 | Coarse rainfall grids | Partial | Only two distinct rainfall series; pooled without false spatial precision. Finer gauges needed. |
| 9 | Unconfirmed negatives | Partial | Label language fixed; alternate 5% overlap sensitivity; no PU model or verified negatives. |
| 10 | Physical event duplication | Partial | Ward-date deduplication and 7-day cluster count; independent incident identity unknown. |
| 11 | Ward discrepancies | Partial | Government corrigenda dated 1 Dec 2025 explain all eight discrepancy IDs; North numbering/name reconciled; exact spatial compliance still unverified. See GAZETTE_WARD_RECONCILIATION.md. |
| 12 | Retrospective boundary vintage | Partial | Explicit vintage and limitation; no historical boundaries supplied. |
| 13 | Land-cover vintage | Partial | 2021 static assumption explicit; no temporal land-cover series. |
| 14 | Impervious vs built-up | Corrected | Research features use named built-up percentage, no conversion to actual imperviousness. |
| 15 | Drainage capacity | Partial | Unioned drain density per ward; no pipe/capacity/connectivity truth. |
| 16 | DEM accuracy | Partial | Reference product agreement retained, not surveyed accuracy. |
| 17 | Hydrological features | Corrected | Priority-flood fill depth, D8 accumulation/direction, TWI proxy, local relief and drainage density; numerical conservation, exploratory only. |
| 18 | Synthetic and real GIS separation | Corrected | Neutral map fallback, separate archive, demo gate; no synthetic artifact mixed with imported static features. |
| 19 | Spatial cross-validation | Corrected | Three corporation holdouts for two candidate families; no independent external geography. |
| 20 | Rolling temporal validation | Corrected | 2022→2023 and 2022–2023→2024 validation; 7-day gaps. |
| 21 | Hyperparameter optimization | Partial | Limited regularisation/class-weight and estimator comparisons, not exhaustive nested search. |
| 22 | Class imbalance | Corrected | Weighted logistic and random forest, F2 evaluation. |
| 23 | Calibration | Corrected | Out-of-time sigmoid, Brier before/after, reliability bins and ECE for report labels only. |
| 24 | Uncertainty | Corrected | 300 seven-day date-block resamples; AP, ROC-AUC, recall intervals. |
| 25 | Explainability | Corrected | Validation permutation importance; no causal interpretation or SHAP. |
| 26 | Baselines | Partial | Seasonal, rainfall logistic and GIS-only baselines; no separately calibrated physical threshold or climatology baseline. |
| 27 | Ablations | Corrected | Eight candidates including weather, GIS-only, and combined. |
| 28 | External validation | Open | Independent data and new test period unavailable. |
| 29 | Real-time latency | Open | Reanalysis prior-day cutoff does not prove operational availability. |
| 30 | Robustness | Partial | Missing-feature and rainfall perturbation diagnostics added; extreme inputs are unvalidated extrapolation. |
| 31 | Research tests | Corrected | Archive scores reproduced, split/order and duplicates checked; hydrology numerical test. |
| 32 | Sample historical inventory | Corrected | Separate GroundsourceReport ORM table, migration 0004, 5,476 reports and paginated API. |
| 33 | Sample incidents | Corrected | Optional DEMO_MODE; existing sample records hidden by default, not deleted. |
| 34 | Research inference | Partial | Date endpoint serves precomputed archived predictions; offline check reproduces actual inference. No arbitrary live inference. |
| 35 | Feature repository | Partial | Versioned research data/provenance manifest; active synthetic static data unchanged, real activation pending. |
| 36 | Nearest-zone domain | Corrected | Existing explicit 5-km refusal and provenance, synthetic/real mismatch guard, documentation. |
| 37 | Rainfall thresholds | Partial | Clearly demonstration rules, no approved local threshold validation. |
| 38 | Distributed scheduler locking | Open | Single-host file lock retained; do not deploy multiple hosts. |
| 39 | Migrations | Corrected | Windows launcher and Docker start enforce upgrade head; fresh SQLite migration tested. |
| 40 | Load testing | Partial | Actual localhost Uvicorn: 120 requests, 8 workers; all passed. Production benchmark absent. |
| 41 | Static risk fallback | Corrected | Grey neutral when unavailable or experimental. |
| 42 | Stale map | Corrected | Three-hour timestamp bounds, latest-per-location endpoint, stale markers suppressed. |
| 43 | Research dashboard | Corrected | Interactive archive date table including GIS comparator and report labels. |
| 44 | Terrain toggles | Corrected | Existing mutually exclusive elevation/slope/landcover controls retained and confirmed. |
| 45 | Overlap and map controls | Partial | Reference fill opacity slider, corrected legend; browser visual QA pending. |
| 46 | Normalized history | Partial | Ward report polygons per km² CSV; reporting effort remains unknown. |
| 47 | Pagination | Partial | Latest-per-location endpoint, paginated historical report and predictions lists; all UI lists not audited. |
| 48 | Browser E2E | Open | Read-only Playwright acceptance/screenshot harness supplied; browser policy blocked local probe. |
| 49 | Accessibility | Open | Existing basic labels and new labelled controls; no formal keyboard/mobile/a11y audit. |
| 50 | npm lockfile | Open | Offline generation failed ENOTCACHED; fresh online npm install required. |
| 51 | Full frontend build | Open | TypeScript passes; Vite/Vitest unverified with cached platform deps. |
| 52 | Security audit | Open | pip-audit unavailable and online npm audit not confirmed. CI commands included. |
| 53 | Docker Python alignment | Corrected | Python 3.13 base and tested core constraints. |
| 54 | Docker runtime | Open | No Docker/PostGIS runtime test. |
| 55 | Docker secrets | Partial | Production secret gate, demo disabled, loopback ports; external deployment requires further review. |
| 56 | Research dependencies | Corrected | Pinned research requirements file includes rasterio, geopandas, pyproj, pyogrio and numba. |
| 57 | Windows clean setup | Open | Windows verification and evidence collector supplied; not executed on Windows. |
| 58 | External delivery | Open | Real SMTP/SMS and official-feed integration not verified. |
| 59 | Backup and restore | Partial | SQLite copy to new file and recovery test; PostgreSQL restore not tested. |
| 60 | CI | Partial | GitHub Actions workflow included; hosted workflow not run. |
| 61 | Abstract | Corrected | Current IEEE-style draft describes the real-source weak-label experiment and synthetic demo. |
| 62 | Research objectives | Corrected | Separate day-level report onset from unvalidated 3-hour target. |
| 63 | Data description | Corrected | Current manuscript and provenance manifest; redistribution terms must be verified. |
| 64 | Outdated metrics | Corrected | Current metrics read directly from release artifacts in paper/content.py. |
| 65 | Actual GIS maps | Corrected | Five real-source GIS figures in revised manuscript. |
| 66 | Low recall and GIS negative result | Corrected | Explicit in manuscript and research dashboard. |
| 67 | Architecture diagrams | Partial | New textual architecture and release data-flow diagram in report addendum; not all prior figures regenerated. |
| 68 | Real screenshots | Open | Requires actual browser run; no fabricated screenshots. |
| 69 | Limitations/reproducibility | Corrected | Current manuscript, release notes, commands and this register. |
| 70 | All academic artifacts synchronized | Partial | Current paper and release report addendum; separate university report and slide deck require final template/evidence review. |

Revision 3 evidence: see `FINAL_VERIFICATION.md`; 67 backend tests, localhost HTTP, integrity and stress diagnostics. No independent hourly labels or external holdout acquired.
