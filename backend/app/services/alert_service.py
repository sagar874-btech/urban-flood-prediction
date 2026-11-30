"""Threshold + model alert evaluation with duplicate suppression."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
import math
from sqlalchemy.orm import Session
from ..core.config import get_settings
from ..models.entities import Alert, AlertRule, AlertEvidence
from . import notification_service

ACTIONS = {
    "Moderate": "Stay informed; avoid known low-lying underpasses if rain intensifies.",
    "High": "Avoid low-lying roads and underpasses; move vehicles to higher ground; keep emergency contacts ready.",
    "Severe": "Do not enter flooded roads; move to higher floors/ground if water rises; follow instructions from local authorities.",
    "Low": "Low estimated risk is not an all-clear; follow official guidance.",
}
SEV_ORDER = {"info": 0, "Moderate": 1, "High": 2, "Severe": 3}

def metric_value(metric: str, prediction: dict | None, inputs: dict) -> float | None:
    if metric == "risk_score":
        return prediction["risk_score"] if prediction else None
    return inputs.get({"rain_1h": "rain_1h", "rain_3h": "rain_3h", "rain_24h": "rain_24h"}.get(metric, ""))

def evaluate(db: Session, area_name: str, location_id: int | None, prediction: dict | None, inputs: dict, *, source_type: str | None = None, weather_as_of: str | None = None) -> list[Alert]:
    if prediction and prediction.get("experimental", True) and not get_settings().demo_mode:
        return []
    cooldown = timedelta(hours=get_settings().alert_cooldown_hours)
    obs_at = None
    if weather_as_of:
        try:
            obs_at = datetime.fromisoformat(weather_as_of.replace('Z','+00:00'))
            if obs_at.tzinfo is None or not timedelta(0) <= datetime.now(timezone.utc)-obs_at <= timedelta(hours=3):
                obs_at = None
        except (ValueError, TypeError): pass
    created = []
    for rule in db.query(AlertRule).filter(AlertRule.enabled.is_(True)).all():
        if source_type is not None and rule.source_type != source_type:
            continue
        # Protect existing database rules as well as newly validated requests.
        if (rule.metric == "risk_score") != (rule.source_type == "model_prediction"):
            continue
        if rule.source_type == "weather_threshold" and obs_at is None:
            continue  # Missing/stale observations cannot create or clear weather alerts.
        val = metric_value(rule.metric, prediction, inputs)
        if val is None or not math.isfinite(val) or val < 0:
            continue
        key = f"rule{rule.id}:loc{location_id}"
        if val < rule.threshold:
            for old in db.query(Alert).filter(Alert.dedup_key == key, Alert.status.in_(["active", "acknowledged"])).all():
                old.status = "expired"
            db.commit()
            continue
        since = datetime.now(timezone.utc) - cooldown
        dup = db.query(Alert).filter(Alert.dedup_key == key, Alert.created_at >= since,
                                     Alert.status.in_(["active", "acknowledged"])).first()
        reason = (f"{rule.name}: {rule.metric}={val:.1f} >= {rule.threshold:g}"
                  + (" (experimental model; not operationally validated)" if rule.metric == "risk_score" and prediction and prediction.get("experimental", True) else "")
                  + (f"; Open-Meteo hourly model analysis at {weather_as_of}; project rainfall threshold, not an official flood warning" if rule.source_type == "weather_threshold" and weather_as_of else ""))
        if dup:
            dup.trigger_reason = reason
            dup.updated_at = datetime.now(timezone.utc)
            if obs_at: db.merge(AlertEvidence(alert_id=dup.id, observation_at=obs_at, checked_at=datetime.now(timezone.utc)))
            db.commit(); continue
        for old in db.query(Alert).filter(Alert.dedup_key == key, Alert.status.in_(["active", "acknowledged"])).all():
            old.status = "expired"
        exp = bool(prediction and prediction.get("experimental", True)) and rule.metric == "risk_score"
        a = Alert(rule_id=rule.id, location_id=location_id, area_name=area_name, severity=rule.severity,
                  source_type=rule.source_type, dedup_key=key, experimental=exp,
                  trigger_reason=reason,
                  recommended_action=ACTIONS.get(rule.severity, ACTIONS["Moderate"]))
        db.flush()  # expire previous alerts before inserting a replacement
        db.add(a); db.flush()
        if obs_at: db.merge(AlertEvidence(alert_id=a.id, observation_at=obs_at, checked_at=datetime.now(timezone.utc)))
        if rule.notify_email and not a.experimental and obs_at:
            notification_service.enqueue(db, a, rule.notify_email, commit=False)
        if obs_at:
            notification_service.notify_subscribers(db, a, commit=False)
        db.commit(); db.refresh(a); created.append(a)
    return created
