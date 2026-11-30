# API reference (`/api/v1`)

Interactive docs: Swagger UI `/docs`, ReDoc `/redoc`, schema `/openapi.json`. Roles: **public**, **user** (any signed-in), **mod** (moderator/admin), **admin**. Errors are `{"detail": ...}`; unavailable data returns **503** with `{"status":"unavailable","code":...,"reason":...}`.

| Method & path | Auth | Purpose |
|---|---|---|
| POST `/auth/register` · `/auth/login` | public (rate-limited) | Create citizen account / get JWT |
| GET `/health` | public | DB, model and scheduler status |
| GET `/dashboard/summary?lat&lon` | public | Counts, current weather, 24 h forecast, latest risk |
| GET `/weather/current?lat&lon` · `/weather/forecast?lat&lon` | public | Normalised Open-Meteo data (cached, timestamped) |
| GET `/locations/search?q` | public | Zone name, postal code, or `"lat, lon"` |
| GET `/flood-zones` · `/flood-zones/{id}` | public | GeoJSON features (`is_sample` flag), paginated |
| GET `/predictions` | public | History; filters `location_id, category, since, until, page, page_size` |
| POST `/predictions` | public (20/min) | Run live prediction `{lat, lon}` |
| GET `/predictions/{id}` · `/predictions/export.csv` | public | Detail incl. inputs / CSV report |
| GET `/analytics/rainfall?lat&lon&start&end` | public | Daily reanalysis rainfall (≤3 years) |
| GET `/analytics/flood-history?format=json\|csv` | public | Historical events (sample rows flagged) |
| GET `/analytics/model-performance` | public | Real evaluation report from last training |
| GET `/alerts` · `/alerts/rules` | public | Filters `status, severity, source_type` |
| POST `/alerts/rules` | admin | Create threshold/model rule |
| PATCH `/alerts/{id}/acknowledge` | mod | Acknowledge |
| GET `/incidents` | public / mod | Public sees validated+resolved (+own pending); `reporter_id` only for mod |
| POST `/incidents` | user (10/h) | multipart: lat, lon, occurred_at, severity, description, image? |
| PATCH `/incidents/{id}` | mod | `{status: validated\|rejected\|resolved\|pending}` |
| GET `/models` · `/models/{id}/metrics` | public | Registered versions and stored evaluations |
| GET `/data-sources/status` | public | Provider status, licences, last success/error |
| POST `/admin/refresh` | admin | Run the refresh cycle now |

## Examples (illustrative — shapes taken from the code, not captured from a live run)
```http
POST /api/v1/predictions
{"lat": 12.9304, "lon": 77.6784}
```
```json
{ "status": "ok", "kind": "experimental_model_prediction", "id": 1,
  "location": {"id": 1, "name": "Bellandur"}, "horizon_hours": 3,
  "probability": 0.42, "risk_score": 42.0, "category": "High", "flag": true,
  "uncertainty": {"calibrated": true, "expected_calibration_error_test": 0.0054, "note": "Calibration measured on held-out data of the training distribution only."},
  "factors": [{"feature": "rain_3h", "value": 21.3, "contribution": 0.18}],
  "weather_as_of": "2026-10-29T09:00:00+00:00", "model_version": "20261028174647", "experimental": true,
  "disclaimer": "Trained on SYNTHETIC data - demonstration only.", "alerts_triggered": [3] }
```
Unavailable:
```json
HTTP 503  {"detail": {"status": "unavailable", "code": "model_unavailable", "reason": "No trained model found. Run: python scripts/train_model.py"}}
```
`code` ∈ `no_static_data · weather_unavailable · stale_weather · model_unavailable · insufficient_data`.
```http
POST /api/v1/auth/login   {"email": "a@example.com", "password": "..."}   →  {"access_token": "...", "token_type": "bearer", "role": "citizen"}
GET  /api/v1/alerts?status=active&severity=High
```
Pagination: `page` (≥1) and `page_size` (≤ endpoint max) → `{total, page, page_size, items}`.
