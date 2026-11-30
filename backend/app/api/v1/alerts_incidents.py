import uuid
import io
from PIL import Image, ImageOps
from fastapi.responses import FileResponse
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session
from ...core.config import get_settings
from ...db.session import get_db
from ...models.entities import Alert, AlertRule, Incident, Location, User, AdvisoryValidity, AlertEvidence
from ...services import gis_service, notification_service
from ...schemas.schemas import AdvisoryIn, AlertRuleIn, IncidentIn, IncidentPatch
from ..dependencies import audit, current_user, current_user_optional, paginate, rate_limit, require_roles

router = APIRouter(tags=["alerts & incidents"])

def _alert(a: Alert, db: Session | None = None):
    from datetime import timezone, timedelta
    ev = db.get(AlertEvidence, a.id) if db else None
    validity = db.query(AdvisoryValidity).filter_by(alert_id=a.id).first() if db and a.source_type=='official' else None
    observed = ev.observation_at.replace(tzinfo=ev.observation_at.tzinfo or timezone.utc) if ev else None
    fresh = bool(observed and timedelta(0) <= datetime.now(timezone.utc)-observed <= timedelta(hours=3))
    return {"id": a.id, "area_name": a.area_name, "severity": a.severity, "source_type": a.source_type,
            "trigger_reason": a.trigger_reason, "recommended_action": a.recommended_action, "status": a.status,
            "experimental": a.experimental, "weather_as_of": observed.isoformat() if observed else None,
            "freshness": "expired" if a.status=='expired' else ("fresh" if fresh else "stale_or_unknown") if a.source_type=='weather_threshold' else "not_applicable",
            "valid_until": validity.valid_until.replace(tzinfo=validity.valid_until.tzinfo or timezone.utc).isoformat() if validity else None,
            "advisory_reference": validity.external_id if validity else None,
            "advisory_issuer": validity.issuer if validity else None,
            "advisory_source_url": validity.source_url if validity else None,
            "issued_at": a.created_at.isoformat(), "updated_at": a.updated_at.isoformat(),
            "data_source": {"model_prediction": "FloodWatch model", "weather_threshold": "Open-Meteo threshold rule",
                            "official": "Admin-republished advisory"}.get(a.source_type, a.source_type)}

@router.get("/alerts")
def list_alerts(status: str | None = None, severity: str | None = None, source_type: str | None = None,
                page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    from ...tasks.scheduler import expire_advisories
    expire_advisories(db)
    q = db.query(Alert).order_by(Alert.created_at.desc())
    for col, v in ((Alert.status, status), (Alert.severity, severity), (Alert.source_type, source_type)):
        if v: q = q.filter(col == v)
    total, rows = paginate(q, page, page_size)
    return {"total": total, "page": page, "page_size": page_size, "items": [_alert(a, db) for a in rows]}

@router.get("/alerts/rules")
def list_rules(db: Session = Depends(get_db)):
    return [{"id": r.id, "name": r.name, "metric": r.metric, "threshold": r.threshold, "severity": r.severity,
             "source_type": r.source_type, "enabled": r.enabled} for r in db.query(AlertRule).all()]

@router.post("/alerts/rules", status_code=201)
def create_rule(body: AlertRuleIn, db: Session = Depends(get_db), user: User = Depends(require_roles("admin"))):
    r = AlertRule(**body.model_dump(mode="json")); db.add(r); db.commit(); db.refresh(r)
    audit(db, user, "create", "alert_rule", r.id, body.model_dump(mode="json", exclude={"notify_email"}))
    return {"id": r.id}

@router.patch("/alerts/{alert_id}/acknowledge")
def acknowledge(alert_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles("admin", "moderator"))):
    from ...tasks.scheduler import expire_advisories
    expire_advisories(db)
    a = db.get(Alert, alert_id)
    if not a: raise HTTPException(404, "Alert not found")
    if a.status == "expired": raise HTTPException(409, "Expired alert cannot be acknowledged")
    a.status, a.acknowledged_by = "acknowledged", user.id; db.commit()
    audit(db, user, "acknowledge", "alert", a.id)
    return _alert(a, db)

@router.post("/alerts/official", status_code=201)
def post_official(body: AdvisoryIn, db: Session = Depends(get_db), user: User = Depends(require_roles("admin"))):
    """Admin republishes an official warning (e.g. from IMD/KSNDMC/BBMP). A source URL is mandatory for provenance."""
    from urllib.parse import urlsplit
    source = urlsplit(body.source_url)
    host = (source.hostname or '').lower()
    allowed = [h.strip().lower() for h in get_settings().official_source_hosts.split(',') if h.strip()]
    if source.scheme != 'https' or source.username or source.password or not any(host==h or host.endswith('.'+h) for h in allowed):
        raise HTTPException(422, 'Source must use an approved authority HTTPS domain. Content still requires administrator verification.')
    if db.query(AdvisoryValidity).filter_by(source_url=body.source_url, external_id=body.external_id).first(): raise HTTPException(409, "Advisory already published")
    loc = db.query(Location).filter(Location.name.ilike(body.area_name)).first()
    a = Alert(area_name=body.area_name, location_id=loc.id if loc else None, severity=body.severity, source_type="official",
              trigger_reason=f"{body.message} (Source: {body.source_url})", dedup_key=f"official:{uuid.uuid4().hex[:12]}", experimental=False,
              recommended_action=body.recommended_action or "Follow instructions from local authorities. In an emergency call 112.")
    from sqlalchemy.exc import IntegrityError
    try:
        db.add(a); db.flush()
        db.add(AdvisoryValidity(alert_id=a.id, external_id=body.external_id, source_url=body.source_url, issuer=body.issuer, source_issued_at=body.source_issued_at, valid_from=body.valid_from, valid_until=body.valid_until))
        notification_service.notify_subscribers(db, a, commit=False)
        db.commit(); db.refresh(a)
    except IntegrityError:
        db.rollback(); raise HTTPException(409, "Advisory already published")
    audit(db, user, "publish_official", "alert", a.id, {"source": body.source_url})
    return _alert(a, db)

@router.patch("/alerts/{alert_id}/expire")
def expire_alert(alert_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles("admin"))):
    a = db.get(Alert, alert_id)
    if not a: raise HTTPException(404, "Alert not found")
    a.status = "expired"; db.commit(); audit(db, user, "expire", "alert", a.id); return _alert(a, db)

# ---------------- incidents ----------------
def sniff_image(data: bytes) -> str | None:
    """Magic-byte detection (do not trust client content-type or filename)."""
    if data.startswith(b"\xff\xd8\xff"): return "jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"): return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP": return "webp"
    return None

def _incident(i: Incident, privileged: bool):
    d = {"id": i.id, "lat": i.lat, "lon": i.lon, "occurred_at": i.occurred_at.isoformat(), "severity": i.severity,
         "description": i.description, "status": i.status, "is_sample": i.is_sample,
         "image_url": f"/api/v1/incidents/{i.id}/image" if i.image_path and (privileged or i.status in ("validated", "resolved")) else None}
    if privileged: d["reporter_id"] = i.reporter_id
    return d  # reporter identity is never exposed publicly

@router.get("/incidents")
def list_incidents(status: str | None = None, severity: str | None = None, q: str | None = Query(None, max_length=80),
                   page: int = Query(1, ge=1), page_size: int = Query(100, ge=1, le=500),
                   db: Session = Depends(get_db), user: User | None = Depends(current_user_optional)):
    priv = bool(user and user.role.name in ("admin", "moderator"))
    from ...core.config import get_settings
    qry = db.query(Incident).order_by(Incident.occurred_at.desc())
    if not get_settings().demo_mode: qry = qry.filter(Incident.is_sample.is_(False))
    if not priv:  # public sees validated/resolved only; reporters also see their own pending
        from sqlalchemy import or_
        qry = qry.filter(or_(Incident.status.in_(["validated", "resolved"]), Incident.reporter_id == (user.id if user else -1)))
    if status: qry = qry.filter(Incident.status == status)
    if severity: qry = qry.filter(Incident.severity == severity)
    if q: qry = qry.filter(Incident.description.ilike(f"%{q}%"))
    total, rows = paginate(qry, page, page_size)
    return {"total": total, "page": page, "page_size": page_size, "items": [_incident(i, priv) for i in rows]}

@router.post("/incidents", status_code=201, dependencies=[Depends(rate_limit(10, 3600))])
async def create_incident(lat: float = Form(...), lon: float = Form(...), occurred_at: datetime = Form(...),
                          severity: str = Form(...), description: str = Form(...), image: UploadFile | None = File(None),
                          db: Session = Depends(get_db), user: User = Depends(current_user)):
    try:
        body = IncidentIn(lat=lat, lon=lon, occurred_at=occurred_at, severity=severity, description=description)
    except ValueError as e:
        raise HTTPException(422, str(e))
    path = None
    if image and image.filename:
        s = get_settings(); data = await image.read(s.max_upload_mb * 1024 * 1024 + 1)
        if len(data) > s.max_upload_mb * 1024 * 1024: raise HTTPException(413, f"Image exceeds {s.max_upload_mb} MB")
        kind = sniff_image(data)
        if kind is None: raise HTTPException(415, "Only JPEG, PNG or WebP images are accepted")
        try:
            with Image.open(io.BytesIO(data)) as im:
                if im.width * im.height > 12_000_000 or getattr(im, 'n_frames', 1) != 1:
                    raise ValueError('Image dimensions or frame count exceed limit')
                im.load()
                clean = ImageOps.exif_transpose(im).convert('RGB')
                out = io.BytesIO(); clean.save(out, format='JPEG', quality=85)
            if len(out.getvalue()) > s.max_upload_mb * 1024 * 1024: raise ValueError('Encoded image too large')
        except Exception:
            raise HTTPException(415, 'Invalid or unsupported image')
        path = f"{uuid.uuid4().hex}.jpg"
        (Path(s.upload_dir) / path).write_bytes(out.getvalue())
    inc = Incident(reporter_id=user.id, lat=body.lat, lon=body.lon, occurred_at=body.occurred_at, severity=body.severity,
                   description=body.description, image_path=path, status="pending")
    try:
        db.add(inc); db.commit(); db.refresh(inc)
    except Exception:
        db.rollback()
        if path: (Path(get_settings().upload_dir) / path).unlink(missing_ok=True)
        raise
    return _incident(inc, False)

@router.get("/incidents/{incident_id}/image")
def incident_image(incident_id: int, db: Session = Depends(get_db), user: User | None = Depends(current_user_optional)):
    inc = db.get(Incident, incident_id)
    if not inc or not inc.image_path: raise HTTPException(404, "Image not found")
    privileged = user and (user.id == inc.reporter_id or user.role.name in ("admin", "moderator"))
    if inc.status not in ("validated", "resolved") and not privileged: raise HTTPException(404, "Image not found")
    root = Path(get_settings().upload_dir).resolve(); path = (root / inc.image_path).resolve()
    if path.parent != root or not path.is_file(): raise HTTPException(404, "Image not found")
    return FileResponse(path, media_type="image/jpeg" if path.suffix == ".jpg" else None, headers={"Cache-Control":"no-store", "X-Content-Type-Options":"nosniff"})

@router.patch("/incidents/{incident_id}")
def update_incident(incident_id: int, body: IncidentPatch, db: Session = Depends(get_db),
                    user: User = Depends(require_roles("admin", "moderator"))):
    inc = db.get(Incident, incident_id)
    if not inc: raise HTTPException(404, "Incident not found")
    old, inc.status = inc.status, body.status; db.commit()
    audit(db, user, "status_change", "incident", inc.id, {"from": old, "to": body.status, "note": body.note})
    return _incident(inc, True)

@router.get("/incidents/export-events.csv")
def export_events(db: Session = Depends(get_db), user: User = Depends(require_roles("admin", "moderator"))):
    """Candidate observations only; moderation does not establish event start/end times."""
    import csv, io
    from datetime import timedelta
    from fastapi.responses import StreamingResponse
    locs = db.query(Location).all(); buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["date", "area", "start_hour", "end_hour", "severity", "source_url", "verified"])
    for i in db.query(Incident).filter(Incident.status.in_(["validated", "resolved"]), Incident.is_sample.is_(False)).all():
        near = gis_service.nearest(i.lat, i.lon, locs, 5.0)
        if not near: continue
        t = i.occurred_at + timedelta(hours=5.5); h = t.hour + t.minute / 60
        w.writerow([t.date().isoformat(), near.name, "", "", i.severity, f"app-incident:{i.id}", "false"])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=incident_events.csv"})
