# Architecture

```mermaid
sequenceDiagram
  participant U as Browser
  participant A as FastAPI
  participant W as Open-Meteo
  participant M as Model (joblib)
  participant D as Database
  U->>A: POST /api/v1/predictions {lat, lon}
  A->>D: nearest location with terrain attributes (≤5 km)
  A->>W: hourly precip/humidity/temp (past 2 d + forecast) — cached, retried
  A->>A: backward-looking rolling features; staleness check (≤3 h)
  A->>M: calibrated probability + occlusion factors
  A->>D: save prediction (inputs, factors, model version)
  A->>A: evaluate alert rules; suppress duplicates within cooldown
  A-->>U: score, category, factors, uncertainty, experimental flag
```

## Layers
- **api/v1** – thin routers: validation, auth, pagination, status codes. **services** – weather, GIS, prediction, alerts, notifications. **ml** – features, training, evaluation, registry, inference. **db/models** – SQLAlchemy ORM; geometry kept as GeoJSON/lat-lon for SQLite portability, with PostGIS geometry columns + GiST indexes added by `database/schema.sql`.
- **tasks/scheduler** – asyncio loop re-running predictions and alert rules per zone every `REFRESH_INTERVAL_MINUTES`; records last success and updates data-source status. Polling (not WebSockets) drives the UI, with a visible "updated" time.

## Design rules enforced in code
1. No fabricated values: missing model / weather / terrain data → HTTP 503 with a machine-readable `code`; missing rolling windows stay NaN and are dropped.
2. Provenance on every output: `kind`, `experimental`, `data_kind`, `source_type`.
3. Time-aware validation; calibration fitted on validation only; threshold chosen for recall (F2).
4. Reporter identity never serialised publicly; images validated by magic bytes and size; secrets redacted from logs.
5. Optional integrations (SMTP) degrade to logged `skipped`, never an error.

## Security summary
PBKDF2-SHA256 (240k iterations) password hashing · HS256 JWT with expiry · role checks (`admin`, `moderator`, `citizen`) · ORM parameterised queries · CORS limited to configured origins and methods · in-memory sliding-window rate limits (single process) · audit log for rules, acknowledgements and incident moderation.
