# Alert system upgrade

## Scope and verified changes
- The background scheduler evaluates rainfall rules independently of the classifier, at the monitored zone centroids. A missing model no longer disables rainfall alerts.
- Fresh hourly Open-Meteo analysis is required. Missing, negative or non-finite precipitation is not zero-filled; gaps invalidate affected rolling windows. Forecast hours are excluded. Stale or missing weather cannot create or clear a weather alert.
- Default seeded rules remain 30 mm in 3 hours (High) and 65 mm in 24 hours (Moderate). These are project-defined thresholds, not validated flood thresholds or official warnings. The existing ML thresholds remain 30 and 60 on its 0–100 score. Synthetic model output remains experimental.
- During a continuous threshold exceedance, repeated alerts are suppressed for the configured cooldown (6 hours by default). Existing alerts are updated; an old active alert is superseded when the cooldown expires. A fresh valid value below threshold expires the alert; a later new crossing can start a new episode. Missing input is not an all-clear. Manual public prediction requests no longer publish or expire zone-wide alerts.
- The health endpoint separates weather and model outcomes. The Alerts page displays last cycle and success/failure counts; the Live Map polls for new alerts every minute. A monitoring failure is not a safety signal.
- Email delivery uses TLS certificate validation, records SMTP status and checks for already accepted delivery to the same recipient for the same alert. Experimental model email remains blocked. SMTP acceptance is not proof of inbox delivery.

## Windows local setup
Use the existing setup instructions in README.md. In backend/.env set:
```
SCHEDULER_ENABLED=true
REFRESH_INTERVAL_MINUTES=5
WEATHER_CACHE_SECONDS=300
ALERT_COOLDOWN_HOURS=6
```
These are suggested demo settings; the default refresh remains 30 minutes. The scheduler starts after a short startup delay and waits the interval after each cycle, so requests and timeouts can lengthen the time between checks. Keep one backend process/worker for local development. Run from backend with its virtual environment activated: `python -m uvicorn app.main:app --port 8000`. In a second terminal run `npm run dev` from frontend. Open http://localhost:5173/alerts and http://localhost:8000/api/v1/health. Alerts appear only if configured thresholds are met. Do not lower real thresholds simply to manufacture an alert; use controlled tests for demonstrations.

## Optional email setup
Set SMTP_HOST, SMTP_PORT (STARTTLS, typically 587), SMTP_USER, SMTP_PASSWORD, SMTP_FROM and PUBLIC_BASE_URL in backend/.env. Use a provider-supported app password or SMTP credential, not a normal account password. Keep credentials private and never include .env in the report or ZIP. Subscribe on the Alerts page and confirm via the email link. For external recipients use a reachable HTTPS public base URL; localhost links work only on the host computer. Without SMTP, dashboard alerts still work. The current mail implementation attempts delivery three times on SMTP failure; rate-limited/failed messages do not have a durable retry queue. Delivery requires provider and network verification.

## Verification and limitations
`python -m pytest -q` from backend: 50 passed, including a controlled 12-zone scan with an absent model, 24 weather-rule triggers, repeated scans, stale weather, cleared thresholds, and an incomplete rainfall window. The SMTP regression uses a fake server; no actual email was sent. `node node_modules/typescript/bin/tsc --noEmit` from frontend passed using the supplied dependencies. No live external weather request, production deployment, browser rendering or official warning-feed integration was verified. Weather alerts are near-real-time, not continuous sensor monitoring. No real flood model has been trained. The original ZIP and report are unchanged.
