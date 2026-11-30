"""Periodic refresh: predictions + alert evaluation for every monitored location. Pure asyncio (no extra deps)."""
from __future__ import annotations
import asyncio, logging
from pathlib import Path
from filelock import FileLock, Timeout
from datetime import datetime, timezone
from ..core.config import get_settings
from ..db.session import SessionLocal
from ..models.entities import DataSource, Location, Alert, AdvisoryValidity, RevokedToken, RateLimitWindow
from ..services import alert_service, prediction_service, weather_alerts, notification_service

log = logging.getLogger(__name__)
state = {"last_run": None, "last_success": None, "last_error": None}

def refresh_once() -> dict:
    # Single-host lock shared by scheduled and manual cycles, including local worker processes.
    lock = FileLock(str(Path(get_settings().upload_dir).resolve() / '.monitoring.lock'), timeout=0)
    try:
        with lock:
            return _refresh_once()
    except Timeout:
        return {"status":"busy", "ok":0, "failed":0, "new_alerts":0}

def _refresh_once() -> dict:
    ok = fail = alerts = weather_ok = weather_fail = 0
    weather_errors = []
    state["last_error"] = None
    with SessionLocal() as db:
        expire_advisories(db)
        db.query(RevokedToken).filter(RevokedToken.expires_at<=datetime.now(timezone.utc)).delete(synchronize_session=False)
        db.query(RateLimitWindow).filter(RateLimitWindow.expires_at<=int(datetime.now(timezone.utc).timestamp())).delete(synchronize_session=False)
        db.commit()
        for loc in db.query(Location).all():
            try:
                inputs, as_of = weather_alerts.rainfall_inputs(loc.lat, loc.lon)
                alerts += len(alert_service.evaluate(db, loc.name, loc.id, None, inputs,
                              source_type="weather_threshold", weather_as_of=as_of))
                weather_ok += 1
            except Exception as e:
                db.rollback(); weather_fail += 1
                weather_errors.append(f"{loc.name}: {type(e).__name__}")
                log.warning("weather alert refresh failed for %s: %s", loc.name, type(e).__name__)
            try:
                res = prediction_service.run_prediction(db, loc.lat, loc.lon)
                if not res.get("experimental", True) or get_settings().demo_mode:
                    alerts += len(alert_service.evaluate(db, loc.name, loc.id, res, res["inputs"], source_type="model_prediction", weather_as_of=res.get("weather_as_of")))
                ok += 1
            except prediction_service.PredictionUnavailable as e:
                fail += 1; state["last_error"] = f"{loc.name}: {e.code}"
                log.warning("refresh skipped %s: %s", loc.name, e.code)
            except Exception:
                db.rollback(); fail += 1; log.exception("refresh failed for %s", loc.name)
        now = datetime.now(timezone.utc)
        ds = db.query(DataSource).filter_by(key="open-meteo").first()
        if ds:
            ds.status = "partial" if weather_ok and weather_fail else "ok" if weather_ok else "error"
            if weather_ok: ds.last_success_at = now
            ds.last_error = "; ".join(weather_errors)[:255] or None
            db.commit()
    state["last_run"] = datetime.now(timezone.utc).isoformat()
    if weather_ok: state["last_success"] = state["last_run"]
    state.update(weather_ok=weather_ok, weather_failed=weather_fail, model_ok=ok, model_failed=fail, weather_errors=weather_errors)
    return {"ok": ok, "failed": fail, "new_alerts": alerts, "weather_ok": weather_ok, "weather_failed": weather_fail}

async def loop():
    s = get_settings()
    await asyncio.sleep(5)
    while True:
        try:
            await asyncio.to_thread(refresh_once)
        except Exception:
            log.exception("scheduler cycle crashed")
        await asyncio.sleep(max(1, s.refresh_interval_minutes) * 60)


def expire_advisories(db):
    now = datetime.now(timezone.utc)
    expired = db.query(Alert).outerjoin(AdvisoryValidity, AdvisoryValidity.alert_id==Alert.id).filter(Alert.source_type=='official', Alert.status!='expired').filter((AdvisoryValidity.id.is_(None)) | (AdvisoryValidity.valid_until<=now)).all()
    for alert in expired: alert.status='expired'
    if expired: db.commit()


async def notification_loop():
    """Drain retries separately from weather monitoring, including during weather outages."""
    await asyncio.sleep(5)
    while True:
        try:
            def drain():
                with SessionLocal() as db:
                    expire_advisories(db)
                    return notification_service.process_queue(db, limit=10)
            state['notification_queue'] = await asyncio.to_thread(drain)
        except Exception:
            log.exception('notification queue cycle failed')
        await asyncio.sleep(60)
