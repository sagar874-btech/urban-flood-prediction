import csv, io, json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import text
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...core.config import get_settings
from ...models.entities import Alert, DataSource, HistoricalFloodEvent, Location, ModelEvaluation, ModelVersion
from ...services import weather_service
from ...tasks import scheduler
from ..dependencies import paginate, rate_limit, require_roles

router = APIRouter(tags=["analytics, models, system"])
REPORTS = Path(__file__).resolve().parents[4] / "ml" / "reports"

@router.get("/health")
def health(db: Session = Depends(get_db)):
    from ...ml import model_registry
    try: db.execute(text("SELECT 1")); db_ok = True
    except Exception: db_ok = False
    try: m = model_registry.describe(); model = {"available": True, **m}
    except model_registry.ModelUnavailable as e: model = {"available": False, "reason": str(e)}
    model["inference_enabled"] = bool(model["available"] and (get_settings().demo_mode or not model.get("experimental", True)))
    return {"status": "ok" if db_ok else "degraded", "database": db_ok, "model": model,
            "demo_mode": get_settings().demo_mode, "scheduler": scheduler.state, "time": datetime.now(timezone.utc).isoformat()}

@router.get("/data-sources/status")
def data_sources(db: Session = Depends(get_db)):
    return [{"key": d.key, "name": d.name, "kind": d.kind, "status": d.status, "license": d.license,
             "attribution": d.attribution, "last_success_at": d.last_success_at.isoformat() if d.last_success_at else None,
             "last_error": d.last_error} for d in db.query(DataSource).all()]

@router.get("/dashboard/summary")
def summary(lat: float | None = None, lon: float | None = None, db: Session = Depends(get_db)):
    from ...core.config import get_settings
    s = get_settings(); lat = lat if lat is not None else s.default_lat; lon = lon if lon is not None else s.default_lon
    out = {"monitored_zones": db.query(Location).filter(Location.elevation_m.isnot(None)).count(),
           "active_alerts": db.query(Alert).filter(Alert.status == "active").count(),
           "weather": {"status": "unavailable"}, "forecast_next_24h_mm": None,
           "risk": {"status": "see /predictions"}, "last_refresh": scheduler.state["last_success"]}
    try:
        out["weather"] = {"status": "ok", **weather_service.current(lat, lon)}
        out["forecast_next_24h_mm"] = weather_service.forecast(lat, lon)["next_24h_mm"]
    except weather_service.WeatherUnavailable as e:
        out["weather"] = {"status": "unavailable", "reason": str(e)}
    from ...models.entities import FloodPrediction
    from ...services.gis_service import nearest
    loc = nearest(lat, lon, db.query(Location).filter(Location.elevation_m.isnot(None)).all())
    p = (db.query(FloodPrediction).filter_by(location_id=loc.id)
         .order_by(FloodPrediction.created_at.desc()).first()) if loc else None
    if p:
        as_of = p.weather_as_of
        if as_of.tzinfo is None: as_of = as_of.replace(tzinfo=timezone.utc)
        if timedelta(0) <= datetime.now(timezone.utc) - as_of <= timedelta(hours=3) and (s.demo_mode or not p.experimental):
            out["risk"] = {"status": "ok", "category": p.category, "risk_score": p.risk_score,
                           "experimental": p.experimental, "as_of": as_of.isoformat(), "location": loc.name}
        else:
            out["risk"] = {"status": "unavailable", "reason": "Experimental prediction disabled" if p.experimental and not s.demo_mode else "Stored weather is stale or future-dated"}
    return out

@router.get("/analytics/rainfall", dependencies=[Depends(rate_limit(20, 60))])
def rainfall(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180),
             start: date | None = None, end: date | None = None):
    end = end or date.today() - timedelta(days=2); start = start or end - timedelta(days=90)
    if start > end or (end - start).days > 366 * 3: raise HTTPException(422, "Invalid date range (max 3 years)")
    try: return weather_service.history(lat, lon, start.isoformat(), end.isoformat())
    except weather_service.WeatherUnavailable as e: raise HTTPException(503, {"status": "unavailable", "reason": str(e)})

@router.get("/analytics/flood-history")
def flood_history(city: str = "Bengaluru", since: date | None = None, until: date | None = None, severity: str | None = None,
                  format: str = Query("json", pattern="^(json|csv)$"), page: int = Query(1, ge=1),
                  page_size: int = Query(100, ge=1, le=1000), db: Session = Depends(get_db)):
    q = db.query(HistoricalFloodEvent).filter(HistoricalFloodEvent.city == city).order_by(HistoricalFloodEvent.occurred_on.desc())
    from ...core.config import get_settings
    if not get_settings().demo_mode: q = q.filter(HistoricalFloodEvent.is_sample.is_(False))
    if since: q = q.filter(HistoricalFloodEvent.occurred_on >= datetime.combine(since, datetime.min.time(), timezone.utc))
    if until: q = q.filter(HistoricalFloodEvent.occurred_on <= datetime.combine(until, datetime.max.time(), timezone.utc))
    if severity: q = q.filter(HistoricalFloodEvent.severity == severity)
    rows = [{"id": e.id, "name": e.name, "date": e.occurred_on.date().isoformat(), "lat": e.lat, "lon": e.lon, "severity": e.severity,
             "rainfall_mm": e.rainfall_mm, "source": e.source, "is_sample": e.is_sample} for e in (q.all() if format == "csv" else paginate(q, page, page_size)[1])]
    if format == "csv":
        buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()) if rows else ["id"]); w.writeheader(); w.writerows(rows)
        return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                                 headers={"Content-Disposition": "attachment; filename=flood_history.csv"})
    return {"total": q.count(), "page": page, "page_size": page_size, "items": rows}

@router.get("/analytics/model-performance")
def model_performance():
    from ...ml import model_registry
    try: md = model_registry.load_latest()["metadata"]
    except model_registry.ModelUnavailable as e: raise HTTPException(503, {"status":"unavailable", "reason":str(e)})
    keep = ("version", "model_name", "trained_at", "data_kind", "experimental", "target", "label_kind", "label_notes", "split", "class_balance", "threshold",
            "threshold_rule", "calibration", "pr_metric", "metrics_test", "uncalibrated_test_brier", "uncalibrated_test_ece",
            "model_comparison_validation", "model_comparison_test", "per_zone_test", "permutation_importance_val")
    return {k: md[k] for k in keep if k in md}

@router.get("/models")
def list_models(db: Session = Depends(get_db)):
    return [{"id": m.id, "version": m.version, "name": m.name, "trained_at": m.trained_at.isoformat(), "data_kind": m.data_kind,
             "experimental": m.experimental} for m in db.query(ModelVersion).order_by(ModelVersion.trained_at.desc()).all()]

@router.get("/models/{model_id}/metrics")
def model_metrics(model_id: int, db: Session = Depends(get_db)):
    m = db.get(ModelVersion, model_id)
    if not m: raise HTTPException(404, "Model not found")
    ev = db.query(ModelEvaluation).filter_by(model_version_id=m.id).all()
    return {"version": m.version, "experimental": m.experimental, "data_kind": m.data_kind,
            "evaluations": [{"split": e.split, "metrics": e.metrics} for e in ev], "details": m.metadata_json}

@router.post("/admin/refresh")
def manual_refresh(user=Depends(require_roles("admin"))):
    return scheduler.refresh_once()
