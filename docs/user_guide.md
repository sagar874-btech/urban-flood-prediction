# User guide

**Overview** – headline stats. Each stat has a badge: *Live (model analysis)*, *Forecast*, *Sample*, or *Unavailable*. "—" means no data, not zero.
**Live Map** – search a zone / postal code / `lat, lon`, toggle layers (zones, risk heat, rainfall, incidents), click a zone or anywhere on the map, then **Run live prediction**. Zone colour = latest model result if one exists, otherwise a static sample class.
**Predictions** – pick a zone and run the model (3 h). Longer horizons show forecast rainfall only. History table and CSV export at the bottom.
**Historical Data** – reanalysis rainfall (daily, monthly totals), flood-event table (sample rows flagged) with CSV export. Prediction-vs-observation needs real observed events and is marked unavailable.
**Alerts** – filter by status, severity, source. Staff can acknowledge; admins can add rules (metric, threshold, severity, optional email).
**Incidents** – sign in, click the map for the location, describe what you saw (no personal details), optionally attach a JPEG/PNG/WebP ≤5 MB. Reports are hidden until a moderator validates them.
**Model Insights** – model version, data kind, test metrics, confusion matrix, importances, class balance, limitations.

Reading a risk score: 0–100 is the calibrated probability of waterlogging within 3 h. Bands: Low <10, Moderate 10–30, High 30–60, Severe ≥60. These bands are for communication, not validated impact thresholds. Always follow official advisories.
