import csv, io
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...models.entities import FloodPrediction
from ...schemas.schemas import PredictionIn
from ...services import alert_service, prediction_service
from ..dependencies import paginate, rate_limit

router = APIRouter(prefix="/predictions", tags=["predictions"])

def _utc_iso(t):
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).isoformat()

def _row(p: FloodPrediction):
    return {"id": p.id, "location_id": p.location_id, "lat": p.lat, "lon": p.lon, "created_at": _utc_iso(p.created_at),
            "horizon_hours": p.horizon_hours, "probability": p.probability, "risk_score": p.risk_score, "category": p.category,
            "model_version": p.model_version, "experimental": p.experimental, "factors": p.factors,
            "weather_as_of": _utc_iso(p.weather_as_of), "rain_1h": (p.inputs or {}).get("rain_1h"), "rain_3h": (p.inputs or {}).get("rain_3h"),
            "rain_24h": (p.inputs or {}).get("rain_24h"), "provenance": (p.inputs or {}).get("_provenance"), "kind": "experimental_model_prediction" if p.experimental else "model_prediction"}

def _query(db, location_id, category, since, until):
    from ...core.config import get_settings
    q = db.query(FloodPrediction).order_by(FloodPrediction.created_at.desc(), FloodPrediction.id.desc())
    if not get_settings().demo_mode: q = q.filter(FloodPrediction.experimental.is_(False))
    if location_id: q = q.filter(FloodPrediction.location_id == location_id)
    if category: q = q.filter(FloodPrediction.category == category)
    if since: q = q.filter(FloodPrediction.created_at >= since)
    if until: q = q.filter(FloodPrediction.created_at <= until)
    return q

@router.get("")
def list_predictions(location_id: int | None = None, category: str | None = None, since: datetime | None = None,
                     until: datetime | None = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
                     db: Session = Depends(get_db)):
    total, rows = paginate(_query(db, location_id, category, since, until), page, page_size)
    return {"total": total, "page": page, "page_size": page_size, "items": [_row(r) for r in rows]}

@router.get("/latest")
def latest_predictions(db: Session = Depends(get_db)):
    from sqlalchemy import func
    from datetime import timedelta
    from ...core.config import get_settings
    now = datetime.now(timezone.utc)
    q = db.query(FloodPrediction.id.label("pid"), func.row_number().over(partition_by=FloodPrediction.location_id, order_by=(FloodPrediction.created_at.desc(), FloodPrediction.id.desc())).label("rn")).filter(FloodPrediction.location_id.isnot(None), FloodPrediction.weather_as_of >= now-timedelta(hours=3), FloodPrediction.weather_as_of <= now)
    if not get_settings().demo_mode: q = q.filter(FloodPrediction.experimental.is_(False))
    ranked = q.subquery()
    rows = db.query(FloodPrediction).join(ranked, FloodPrediction.id == ranked.c.pid).filter(ranked.c.rn == 1).all()
    return {"items": [_row(p) for p in rows], "total": len(rows), "page": 1, "page_size": len(rows)}

@router.get("/export.csv")
def export_csv(location_id: int | None = None, category: str | None = None, since: datetime | None = None,
               until: datetime | None = None, db: Session = Depends(get_db)):
    rows = _query(db, location_id, category, since, until).limit(10000).all()
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["id", "created_at", "lat", "lon", "location_id", "horizon_h", "risk_score", "probability", "category", "model_version", "experimental"])
    for p in rows:
        w.writerow([p.id, _utc_iso(p.created_at), p.lat, p.lon, p.location_id, p.horizon_hours, p.risk_score,
                    round(p.probability, 4), p.category, p.model_version, p.experimental])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=floodwatch_predictions.csv"})

@router.post("", status_code=201, dependencies=[Depends(rate_limit(20, 60))])
def create_prediction(body: PredictionIn, db: Session = Depends(get_db)):
    try:
        res = prediction_service.run_prediction(db, body.lat, body.lon)
    except prediction_service.PredictionUnavailable as e:
        raise HTTPException(503, {"status": "unavailable", "code": e.code, "reason": e.reason})
    # Only scheduled centroid checks publish zone-wide alerts.
    res["alerts_triggered"] = []
    return res

@router.get("/{pred_id}")
def get_prediction(pred_id: int, db: Session = Depends(get_db)):
    p = db.get(FloodPrediction, pred_id)
    from ...core.config import get_settings
    if not p or (p.experimental and not get_settings().demo_mode): raise HTTPException(404, "Prediction not found")
    return {**_row(p), "inputs": {k: v for k, v in (p.inputs or {}).items() if k != "_provenance"}}
