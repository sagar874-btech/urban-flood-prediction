# Making it available to the public

Do this only after the model is trained on real data and verified (see `docs/real_data_guide.md`).

1. **Host:** a small VPS or PaaS running `docker compose up -d` (PostgreSQL/PostGIS + backend + frontend). Put it behind HTTPS (e.g. Caddy or Cloudflare) — never serve logins over plain HTTP.
2. **Production settings (`.env`):** `APP_ENV=production`, a long random `SECRET_KEY`, `DATABASE_URL` to PostgreSQL, `CORS_ORIGINS=https://your-domain`, `PUBLIC_BASE_URL=https://your-domain`, `ADMIN_EMAIL/PASSWORD` for the first admin (then remove them).
3. **Email:** set `SMTP_*` with a transactional-email provider so confirmation and alert emails work; subscriptions use confirmation links (double opt-in).
4. **Map tiles:** the default public OSM tile server is for light use only — set `VITE_TILE_URL` to a provider you're allowed to use at your traffic level.
5. **Weather API terms:** Open-Meteo's free tier is non-commercial and rate-limited; use a commercial plan (`OPEN_METEO_API_KEY`) if required by your use.
6. **Scaling:** run a single backend process (the scheduler, rate limiter and weather cache are in-process). For several workers, move rate limiting to Redis and run the scheduler in one instance only.
7. **Backups:** schedule `pg_dump`; the DB holds subscriber emails and incident reports.
8. **Privacy & law:** you collect emails and user reports. Publish a privacy notice, only keep what you need, restrict DB access, and check the data-protection rules that apply to you. Incident photos may show people or vehicles — moderate before publishing.
9. **Responsible messaging:** keep the "not an official warning" notice; only post official advisories with a source link; do not present model output as an official forecast. Experimental/synthetic model alerts are never emailed.
10. **Monitoring:** watch `/api/v1/health` and `/api/v1/data-sources/status`; alert on stale weather or a failing scheduler.
