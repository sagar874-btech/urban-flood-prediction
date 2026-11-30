# Limitations

1. **Bundled model is synthetic.** It learns a simulator's rule; its high scores are not real-world skill. Run `scripts\use_real_data.ps1` to train on real data (never executed by the author — no internet in the build environment).
1b. **Real flood labels must come from you.** Without an events file only a heavy-rain nowcast can be trained, which is not a flood model. Reanalysis rainfall misses local cloudbursts; OSM-derived drainage/built-up values are approximations.
2. **Illustrative GIS attributes.** Zone squares, elevations, drain distances, impervious % and flood frequencies are invented for testing.
3. **Not an official warning system.** No IMD/KSNDMC/BBMP feed is integrated; `official` alerts can only come from a future importer.
4. **Weather source.** Open-Meteo analysis/forecast, not gauge observations; local convective rain is often under-resolved.
5. **Scope of prediction.** 3-hour occurrence only. No depth, extent or arrival time. 6/12/24 h views show forecast rainfall, not model risk.
6. **Calibration** is measured only on held-out data from the same (synthetic) distribution.
7. **Operational:** in-memory rate limiter and weather cache (single process); no SMS provider; Alembic initial revision not generated; scheduler loops zones sequentially.
8. **Verification gap:** backend, frontend, Docker and PostGIS were not executed end-to-end by the author (see `docs/acceptance_checklist.md`).
9. **Open-Meteo free tier** is non-commercial and rate-limited.
10. **Subscriptions:** email only (no SMS/WhatsApp); per-recipient 60 s rate limit may drop closely spaced alerts; subscriber alerts exclude experimental-model alerts by design.
11. **Official warnings** are posted manually by an admin with a source URL; there is no automatic IMD/KSNDMC ingestion.
