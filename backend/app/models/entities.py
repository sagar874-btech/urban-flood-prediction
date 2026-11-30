"""ORM models. Geometry is stored as GeoJSON (JSON) so the same models run on SQLite and PostgreSQL.
With PostGIS, database/schema.sql adds native geometry columns + GiST indexes (see docs/architecture.md)."""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from ..db.base import Base

def now() -> datetime:
    return datetime.now(timezone.utc)

class Stamped:
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

class Role(Stamped, Base):
    __tablename__ = "roles"
    name: Mapped[str] = mapped_column(String(32), unique=True)
    permissions: Mapped[list] = mapped_column(JSON, default=list)

class User(Stamped, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str] = mapped_column(String(255))
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    role: Mapped[Role] = relationship()

class AdministrativeArea(Stamped, Base):
    __tablename__ = "administrative_areas"
    name: Mapped[str] = mapped_column(String(120), index=True)
    level: Mapped[str] = mapped_column(String(32))  # city | zone | ward
    city: Mapped[str] = mapped_column(String(80), default="Bengaluru", index=True)
    geometry: Mapped[Optional[dict]] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(160), default="illustrative sample")

class Location(Stamped, Base):
    __tablename__ = "locations"
    name: Mapped[str] = mapped_column(String(120), index=True)
    city: Mapped[str] = mapped_column(String(80), default="Bengaluru", index=True)
    postal_code: Mapped[Optional[str]] = mapped_column(String(12), index=True)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    area_id: Mapped[Optional[int]] = mapped_column(ForeignKey("administrative_areas.id"))
    # static terrain/land-use attributes used as model features (illustrative until real data imported)
    elevation_m: Mapped[Optional[float]] = mapped_column(Float)
    slope_deg: Mapped[Optional[float]] = mapped_column(Float)
    drain_dist_km: Mapped[Optional[float]] = mapped_column(Float)
    impervious_pct: Mapped[Optional[float]] = mapped_column(Float)
    hist_flood_freq: Mapped[Optional[float]] = mapped_column(Float)
    attributes_source: Mapped[str] = mapped_column(String(160), default="illustrative sample")

class FloodRiskZone(Stamped, Base):
    __tablename__ = "flood_risk_zones"
    name: Mapped[str] = mapped_column(String(120), index=True)
    city: Mapped[str] = mapped_column(String(80), default="Bengaluru", index=True)
    location_id: Mapped[Optional[int]] = mapped_column(ForeignKey("locations.id"))
    geometry: Mapped[dict] = mapped_column(JSON)  # GeoJSON Polygon
    static_risk_class: Mapped[str] = mapped_column(String(16), default="unrated")
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True)
    source: Mapped[str] = mapped_column(String(200), default="illustrative sample polygon - not an official boundary")

class WeatherObservation(Stamped, Base):
    __tablename__ = "weather_observations"
    lat: Mapped[float] = mapped_column(Float); lon: Mapped[float] = mapped_column(Float)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    precipitation_mm: Mapped[Optional[float]] = mapped_column(Float)
    temperature_c: Mapped[Optional[float]] = mapped_column(Float)
    humidity_pct: Mapped[Optional[float]] = mapped_column(Float)
    wind_kmh: Mapped[Optional[float]] = mapped_column(Float)
    provider: Mapped[str] = mapped_column(String(40), default="open-meteo")
    kind: Mapped[str] = mapped_column(String(24), default="model_analysis")  # model_analysis | station | seeded
    __table_args__ = (UniqueConstraint("lat", "lon", "observed_at", "provider"),)

class WeatherForecast(Stamped, Base):
    __tablename__ = "weather_forecasts"
    lat: Mapped[float] = mapped_column(Float); lon: Mapped[float] = mapped_column(Float)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    precipitation_mm: Mapped[Optional[float]] = mapped_column(Float)
    provider: Mapped[str] = mapped_column(String(40), default="open-meteo")

class ModelVersion(Stamped, Base):
    __tablename__ = "model_versions"
    version: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    data_kind: Mapped[str] = mapped_column(String(32))
    experimental: Mapped[bool] = mapped_column(Boolean, default=True)
    artifact_path: Mapped[str] = mapped_column(String(255))
    metadata_json: Mapped[dict] = mapped_column(JSON)

class ModelEvaluation(Stamped, Base):
    __tablename__ = "model_evaluations"
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"), index=True)
    split: Mapped[str] = mapped_column(String(16))
    metrics: Mapped[dict] = mapped_column(JSON)

class FloodPrediction(Stamped, Base):
    __tablename__ = "flood_predictions"
    location_id: Mapped[Optional[int]] = mapped_column(ForeignKey("locations.id"), index=True)
    lat: Mapped[float] = mapped_column(Float); lon: Mapped[float] = mapped_column(Float)
    model_version: Mapped[str] = mapped_column(String(32))
    horizon_hours: Mapped[int] = mapped_column(Integer, default=3)
    probability: Mapped[float] = mapped_column(Float)
    risk_score: Mapped[float] = mapped_column(Float)
    category: Mapped[str] = mapped_column(String(16), index=True)
    experimental: Mapped[bool] = mapped_column(Boolean, default=True)
    factors: Mapped[list] = mapped_column(JSON, default=list)
    inputs: Mapped[dict] = mapped_column(JSON, default=dict)
    weather_as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (Index("ix_pred_loc_time", "location_id", "created_at"),)

class HistoricalFloodEvent(Stamped, Base):
    __tablename__ = "historical_flood_events"
    name: Mapped[str] = mapped_column(String(160))
    city: Mapped[str] = mapped_column(String(80), default="Bengaluru", index=True)
    occurred_on: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    lat: Mapped[float] = mapped_column(Float); lon: Mapped[float] = mapped_column(Float)
    severity: Mapped[str] = mapped_column(String(16), default="unknown")
    rainfall_mm: Mapped[Optional[float]] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(200))
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)

class Incident(Stamped, Base):
    __tablename__ = "incidents"
    reporter_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))  # never exposed publicly
    lat: Mapped[float] = mapped_column(Float); lon: Mapped[float] = mapped_column(Float)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    severity: Mapped[str] = mapped_column(String(16))
    description: Mapped[str] = mapped_column(Text)
    image_path: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)  # pending|validated|rejected|resolved
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)

class AlertRule(Stamped, Base):
    __tablename__ = "alert_rules"
    name: Mapped[str] = mapped_column(String(120))
    metric: Mapped[str] = mapped_column(String(24))  # risk_score | rain_1h | rain_3h | rain_24h
    threshold: Mapped[float] = mapped_column(Float)
    severity: Mapped[str] = mapped_column(String(16))
    source_type: Mapped[str] = mapped_column(String(24))  # model_prediction | weather_threshold
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    notify_email: Mapped[Optional[str]] = mapped_column(String(255))

class Alert(Stamped, Base):
    __tablename__ = "alerts"
    rule_id: Mapped[Optional[int]] = mapped_column(ForeignKey("alert_rules.id"))
    location_id: Mapped[Optional[int]] = mapped_column(ForeignKey("locations.id"), index=True)
    area_name: Mapped[str] = mapped_column(String(120))
    severity: Mapped[str] = mapped_column(String(16), index=True)
    source_type: Mapped[str] = mapped_column(String(24))  # official | weather_threshold | model_prediction
    trigger_reason: Mapped[str] = mapped_column(Text)
    recommended_action: Mapped[str] = mapped_column(Text)
    dedup_key: Mapped[str] = mapped_column(String(120), index=True)
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)  # active|acknowledged|expired
    acknowledged_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
    experimental: Mapped[bool] = mapped_column(Boolean, default=False)

class AlertDeliveryLog(Stamped, Base):
    __tablename__ = "alert_delivery_logs"
    alert_id: Mapped[int] = mapped_column(ForeignKey("alerts.id"), index=True)
    channel: Mapped[str] = mapped_column(String(16))
    recipient_hash: Mapped[str] = mapped_column(String(64))  # hash, not the raw address
    status: Mapped[str] = mapped_column(String(16))
    error: Mapped[Optional[str]] = mapped_column(String(255))
    attempts: Mapped[int] = mapped_column(Integer, default=1)

class DataSource(Stamped, Base):
    __tablename__ = "data_sources"
    key: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(24))  # live_api | static_dataset | model
    license: Mapped[Optional[str]] = mapped_column(String(120))
    attribution: Mapped[Optional[str]] = mapped_column(String(255))
    last_success_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(16), default="unknown")

class AuditLog(Stamped, Base):
    __tablename__ = "audit_logs"
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(64), index=True)
    entity: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[Optional[str]] = mapped_column(String(32))
    detail: Mapped[Optional[dict]] = mapped_column(JSON)

class AlertSubscription(Stamped, Base):
    """Public email subscription. Stores the address (needed to send) - protect the DB; never expose via the API."""
    __tablename__ = "alert_subscriptions"
    email: Mapped[str] = mapped_column(String(255), index=True)
    location_id: Mapped[Optional[int]] = mapped_column(ForeignKey("locations.id"))  # None = all areas
    min_severity: Mapped[str] = mapped_column(String(16), default="High")
    token: Mapped[str] = mapped_column(String(64), unique=True)
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (UniqueConstraint("email", "location_id"),)

class NotificationJob(Stamped, Base):
    """Persistent email retry queue; subscriber address is resolved at send time."""
    __tablename__ = 'notification_jobs'
    alert_id: Mapped[int] = mapped_column(ForeignKey('alerts.id'), index=True)
    recipient_hash: Mapped[str] = mapped_column(String(64))
    # Rule recipients are stored only for explicitly configured rule emails.
    recipient: Mapped[Optional[str]] = mapped_column(String(255))
    subscription_id: Mapped[Optional[int]] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default='pending', index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    last_error: Mapped[Optional[str]] = mapped_column(String(255))
    __table_args__ = (UniqueConstraint('alert_id', 'recipient_hash'),)

class AdvisoryValidity(Stamped, Base):
    __tablename__ = 'advisory_validity'
    alert_id: Mapped[int] = mapped_column(ForeignKey('alerts.id'), unique=True)
    external_id: Mapped[str] = mapped_column(String(160))
    source_url: Mapped[str] = mapped_column(String(300))
    issuer: Mapped[str] = mapped_column(String(120))
    source_issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    __table_args__ = (UniqueConstraint('source_url', 'external_id'),)

class RevokedToken(Base):
    __tablename__ = 'revoked_tokens'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

class RateLimitWindow(Base):
    __tablename__ = 'rate_limit_windows'
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    window_start: Mapped[int] = mapped_column(Integer, primary_key=True)
    expires_at: Mapped[int] = mapped_column(Integer, index=True)
    count: Mapped[int] = mapped_column(Integer, default=1)

class AlertEvidence(Base):
    """Separate source observation time from mutable alert acknowledgement timestamps."""
    __tablename__ = 'alert_evidence'
    alert_id: Mapped[int] = mapped_column(ForeignKey('alerts.id'), primary_key=True)
    observation_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

class GroundsourceReport(Base):
    """Reported extent and date interval, not verified flood observation."""
    __tablename__ = 'groundsource_reports'
    uuid: Mapped[str] = mapped_column(String(64), primary_key=True)
    start_date: Mapped[str] = mapped_column(String(10), index=True)
    end_date: Mapped[str] = mapped_column(String(10))
    source_area_km2: Mapped[float] = mapped_column(Float)
    ward_matches: Mapped[int] = mapped_column(Integer)
    geometry_wkt: Mapped[str] = mapped_column(Text)
