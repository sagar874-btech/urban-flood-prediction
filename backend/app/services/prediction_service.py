"""Builds model features for a point from live weather + stored static attributes, runs the model, persists history."""
from __future__ import annotations
import logging
from datetime import datetime, timezone
import pandas as pd
from sqlalchemy.orm import Session
from ..ml.features import FEATURE_COLUMNS, add_rainfall_features
from ..ml.model_registry import ModelUnavailable
from ..ml.predict import InsufficientData, predict as ml_predict
from ..ml.zones import STATIC_FEATURES
from ..models.entities import FloodPrediction, Location, FloodRiskZone
from . import gis_service, weather_service

log = logging.getLogger(__name__)
MAX_STALENESS_H = 3

class PredictionUnavailable(Exception):
    def __init__(self, reason: str, code: str = "unavailable"):
        super().__init__(reason); self.reason, self.code = reason, code

def build_features(db: Session, lat: float, lon: float) -> tuple[dict, Location, datetime, dict]:
    locations = db.query(Location).filter(Location.elevation_m.isnot(None)).all()
    eligible = {l.id: l for l in locations}
    matches = [eligible[z.location_id] for z in db.query(FloodRiskZone).filter_by(is_sample=False).all()
               if z.location_id in eligible and gis_service.point_in_geometry(lat, lon, z.geometry)]
    loc = gis_service.nearest(lat, lon, matches, max_km=float('inf')) if matches else gis_service.nearest(lat, lon, locations)
    if loc is None:
        raise PredictionUnavailable("No terrain/drainage attributes within 5 km of this point; import geodata "
                                    "(scripts/import_geodata.py) before predicting here.", "no_static_data")
    try:
        df, meta = weather_service.hourly_frame(lat, lon)
    except weather_service.WeatherUnavailable as e:
        raise PredictionUnavailable(str(e), "weather_unavailable")
    if meta.get("_stale"):
        raise PredictionUnavailable("Weather cache could not be refreshed.", "stale_weather")
    now = pd.Timestamp(datetime.now(timezone.utc))
    now_h = now.floor("h")
    obs = df[df["time"] <= now_h].copy()
    if obs.empty or (now - obs["time"].max()) > pd.Timedelta(hours=MAX_STALENESS_H):
        raise PredictionUnavailable("Weather data is stale.", "stale_weather")
    obs["zone_id"] = 0
    for c in STATIC_FEATURES:
        obs[c] = getattr(loc, c)
    try:
        obs = add_rainfall_features(obs)
    except ValueError as e:
        raise PredictionUnavailable(str(e), "insufficient_data") from e
    row = obs.sort_values("time").iloc[-1]
    feats = {c: (None if pd.isna(row[c]) else float(row[c])) for c in FEATURE_COLUMNS}
    provenance = {"weather_kind": "model_analysis", "weather_provider": "Open-Meteo",
                  "weather_cached": bool(meta.get("_cached")),
                  "static_source": loc.attributes_source,
                  "static_assignment": "polygon_containment" if matches else "nearest_zone_approximation",
                  "static_distance_km": round(gis_service.haversine_km(lat, lon, loc.lat, loc.lon), 3),
                  "model_kind": "experimental"}
    return feats, loc, row["time"].to_pydatetime(), provenance

def run_prediction(db: Session, lat: float, lon: float) -> dict:
    from ..core.config import get_settings
    from ..ml import model_registry
    try: md = model_registry.load_latest()["metadata"]
    except ModelUnavailable as e: raise PredictionUnavailable(str(e), "model_unavailable")
    if not get_settings().demo_mode:
        if md.get("experimental", True):
            raise PredictionUnavailable("Experimental model disabled. Set DEMO_MODE=true only for a controlled demonstration.", "demo_disabled")
    feats, loc, as_of, provenance = build_features(db, lat, lon)
    if md.get("data_kind") == "synthetic" and loc.attributes_source != "illustrative sample":
        raise PredictionUnavailable("Synthetic artifact cannot be used with imported real static features.", "feature_provenance_mismatch")
    try:
        res = ml_predict(feats)
    except ModelUnavailable as e:
        raise PredictionUnavailable(str(e), "model_unavailable")
    except InsufficientData as e:
        raise PredictionUnavailable(str(e), "insufficient_data")
    row = FloodPrediction(location_id=loc.id, lat=lat, lon=lon, model_version=res["model_version"],
                          horizon_hours=res["horizon_hours"], probability=res["probability"],
                          risk_score=res["risk_score"], category=res["category"], experimental=res["experimental"],
                          factors=res["factors"], inputs={**feats, "_provenance": provenance}, weather_as_of=as_of)
    db.add(row); db.commit(); db.refresh(row)
    return {**res, "id": row.id, "location_id": loc.id, "lat": lat, "lon": lon, "location": {"id": loc.id, "name": loc.name}, "weather_as_of": as_of.isoformat(),
            "created_at": row.created_at.isoformat(), "inputs": feats, "provenance": provenance}
