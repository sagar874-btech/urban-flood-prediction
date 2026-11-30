import re
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...models.entities import FloodRiskZone, Location
from ...services import gis_service, weather_service
from ..dependencies import paginate, rate_limit

router = APIRouter(tags=["weather & gis"])

def _wx(fn, *a):
    try: return fn(*a)
    except ValueError as e: raise HTTPException(422, str(e))
    except weather_service.WeatherUnavailable as e:
        raise HTTPException(503, {"status": "unavailable", "reason": str(e)})

@router.get("/weather/current", dependencies=[Depends(rate_limit(60, 60))])
def weather_current(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180)):
    return _wx(weather_service.current, lat, lon)

@router.get("/weather/forecast", dependencies=[Depends(rate_limit(30, 60))])
def weather_forecast(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180)):
    return _wx(weather_service.forecast, lat, lon)

@router.get("/locations/search")
def search_locations(q: str = Query(min_length=2, max_length=80), db: Session = Depends(get_db)):
    m = re.match(r"^\s*(-?\d+(\.\d+)?)\s*,\s*(-?\d+(\.\d+)?)\s*$", q)
    if m:
        lat, lon = float(m.group(1)), float(m.group(3))
        if not (-90 <= lat <= 90 and -180 <= lon <= 180): raise HTTPException(422, "Coordinates out of range")
        return {"results": [{"name": f"{lat:.4f}, {lon:.4f}", "lat": lat, "lon": lon, "type": "coordinates"}]}
    like = f"%{q.strip()}%"
    rows = db.query(Location).filter(or_(Location.name.ilike(like), Location.postal_code == q.strip())).limit(15).all()
    return {"results": [{"id": r.id, "name": r.name, "city": r.city, "lat": r.lat, "lon": r.lon, "type": "monitored_zone"} for r in rows]}

def _feature(z: FloodRiskZone, loc: Location | None):
    return {"type": "Feature", "id": z.id, "geometry": z.geometry,
            "properties": {"id": z.id, "name": z.name, "static_risk_class": z.static_risk_class, "is_sample": z.is_sample,
                           "source": z.source, "location_id": z.location_id,
                           "centroid": [loc.lat, loc.lon] if loc else None}}

@router.get("/flood-zones")
def flood_zones(city: str = "Bengaluru", page: int = Query(1, ge=1), page_size: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    q = db.query(FloodRiskZone).filter(FloodRiskZone.city == city).order_by(FloodRiskZone.id)
    total, rows = paginate(q, page, page_size)
    locs = {l.id: l for l in db.query(Location).filter(Location.id.in_([r.location_id for r in rows if r.location_id])).all()}
    return {"type": "FeatureCollection", "total": total, "page": page, "page_size": page_size,
            "features": [_feature(z, locs.get(z.location_id)) for z in rows]}

@router.get("/flood-zones/{zone_id}")
def flood_zone(zone_id: int, db: Session = Depends(get_db)):
    z = db.get(FloodRiskZone, zone_id)
    if not z: raise HTTPException(404, "Zone not found")
    return _feature(z, db.get(Location, z.location_id) if z.location_id else None)
