# Current project report addendum — examiner revision

Use this material to revise the university report and presentation. It supersedes earlier synthetic-only results and any description that claims verified three-hour prediction. This is not a replacement for the signed university report, similarity report, or supervisor approval.

## Revised scope and objectives
Collect and validate publicly available geographical and historical report datasets; derive terrain, drainage and land-cover attributes; evaluate whether GIS adds predictive value to retrospective report-onset classification; build a provenance-aware academic interface; retain hourly simulation solely for controlled demonstrations pending verified timed observations.

## Architecture
```mermaid
flowchart TD
  A[Actual GIS and historical weather] --> B[Versioned research features]
  C[Groundsource report dates and polygons] --> D[Ward-date weak labels]
  B --> E[Retrospective research models]
  D --> E
  E --> F[Archived research evaluation API]
  C --> G[Separate historical inventory DB]
  F --> H[Research dashboard]
  G --> H
  A --> I[GIS explorer]
  J[Live weather provider] --> K[Weather analysis and demonstration rules]
  L[Synthetic model and sample attributes] --> M[Explicit demo mode only]
  M --> N[Experimental score only; no external notifications]
```

## Results and limitations
Use the values in `ml/historical_reports_v2/evaluation.json` and `ml/reports/metrics_latest.json` separately. Do not combine them. The former uses real-source weak labels with reused 2025 evaluation; the latter is synthetic and measures simulated-rule recovery. The selected research model is weather-only and has no within-day spatial differentiation; a separately labelled GIS comparator provides spatially differentiated scores, without establishing predictive improvement. No model validates physical three-hour floods. Copy source-attributed figures from `data/terrain/`, `data/landcover/`, `data/geojson/` and `data/historical_evidence/groundsource/`. Use actual screenshots only after successful local execution. Document the missing KSNDMC observations, unresolved boundary authority and unverified deployment.

## Reproducibility
See START_HERE.md and EXAMINER_CORRECTIONS.md. The current paper is under paper/; the earlier paper is archived under paper/legacy and must not be submitted as the current version. Review references, authorship, university template and institutional AI-use requirements with the supervisor before submission.

## Revision 3 verification evidence
67 automated backend tests passed; actual Uvicorn localhost HTTP test passed 120/120 requests (eight workers). See `FINAL_VERIFICATION.md` for scope, browser/online blockers, and updated ward corrigenda evidence. Do not present the unexecuted Windows acceptance checks as completed or use placeholder screenshots.
