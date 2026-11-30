"""Create tables and seed CLEARLY LABELLED sample data. Run: python -m app.db.init_db (from backend/)."""
from __future__ import annotations
import json, logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from ..core.config import get_settings
from ..core.security import hash_password
from ..ml.zones import ZONES, ZONE_COLUMNS
from ..models.entities import *  # noqa
from ..services.gis_service import square_polygon
from .base import Base
from .session import SessionLocal, engine

log = logging.getLogger(__name__)

def init(seed: bool = True):
    Base.metadata.create_all(engine)
    if not seed: return
    s = get_settings()
    with SessionLocal() as db:
        if not db.query(Role).first():
            db.add_all([Role(name="admin", permissions=["*"]),
                        Role(name="moderator", permissions=["incident:moderate", "alert:ack"]),
                        Role(name="citizen", permissions=["incident:create"])])
            db.commit()
        if s.admin_email and s.admin_password and not db.query(User).filter_by(email=s.admin_email.lower()).first():
            admin = db.query(Role).filter_by(name="admin").one()
            db.add(User(email=s.admin_email.lower(), display_name="Administrator",
                        password_hash=hash_password(s.admin_password), role_id=admin.id)); db.commit()
        if not db.query(DataSource).first():
            db.add_all([
                DataSource(key="open-meteo", name="Open-Meteo forecast + archive", kind="live_api", license="CC BY 4.0",
                           attribution="Weather data by Open-Meteo.com", status="unknown"),
                DataSource(key="osm-tiles", name="OpenStreetMap basemap tiles", kind="live_api", license="ODbL",
                           attribution="(c) OpenStreetMap contributors", status="unknown"),
                DataSource(key="sample-zones", name="Illustrative Bengaluru zones", kind="static_dataset",
                           license="project sample", attribution="Illustrative values, not survey data", status="seeded"),
                DataSource(key="flood-model", name="FloodWatch gradient-boosting model", kind="model", status="unknown"),
                DataSource(key="official-alerts", name="Official warnings (IMD / KSNDMC)", kind="live_api",
                           attribution="NOT INTEGRATED - no verified machine-readable feed wired in", status="not_integrated"),
            ]); db.commit()
        if not db.query(Location).first():
            for z in ZONES:
                m = dict(zip(ZONE_COLUMNS, z))
                loc = Location(name=m["zone_name"], lat=m["lat"], lon=m["lon"], elevation_m=m["elevation_m"],
                               slope_deg=m["slope_deg"], drain_dist_km=m["drain_dist_km"],
                               impervious_pct=m["impervious_pct"], hist_flood_freq=m["hist_flood_freq"])
                db.add(loc); db.flush()
                cls = "high" if m["hist_flood_freq"] >= 0.6 else "moderate" if m["hist_flood_freq"] >= 0.35 else "low"
                db.add(FloodRiskZone(name=m["zone_name"], location_id=loc.id, geometry=square_polygon(m["lat"], m["lon"]),
                                     static_risk_class=cls))
            db.commit()
        if not db.query(AlertRule).first():
            db.add_all([
                AlertRule(name="Model risk high", metric="risk_score", threshold=30, severity="High", source_type="model_prediction"),
                AlertRule(name="Model risk severe", metric="risk_score", threshold=60, severity="Severe", source_type="model_prediction"),
                AlertRule(name="Heavy rain 3h", metric="rain_3h", threshold=30, severity="High", source_type="weather_threshold"),
                AlertRule(name="Rain 24h accumulation", metric="rain_24h", threshold=65, severity="Moderate", source_type="weather_threshold"),
            ]); db.commit()
        if s.demo_mode and not db.query(Incident).first():
            now = datetime.now(timezone.utc)
            for i, (n, sev) in enumerate([("Bellandur", "High"), ("Silk Board", "Moderate"), ("Hebbal", "Low")]):
                z = next(zz for zz in ZONES if zz[1] == n)
                db.add(Incident(lat=z[2] + 0.002, lon=z[3] - 0.002, occurred_at=now - timedelta(days=30 + i), severity=sev,
                                status="validated", is_sample=True,
                                description=f"SAMPLE RECORD (not a real report): waterlogging near {n}."))
            db.commit()
        if s.demo_mode and not db.query(HistoricalFloodEvent).first():
            for i, z in enumerate(ZONES[:6]):
                db.add(HistoricalFloodEvent(name=f"SAMPLE event {i + 1} - {z[1]}", occurred_on=datetime(2022, 9, 1 + i * 3, tzinfo=timezone.utc),
                                            lat=z[2], lon=z[3], severity="unknown", rainfall_mm=None, is_sample=True,
                                            source="Placeholder row for UI testing. Replace via scripts/import_geodata.py with a cited dataset."))
            db.commit()
        if not s.demo_mode:
            db.query(Alert).filter(Alert.experimental.is_(True), Alert.status.in_(["active", "acknowledged"])).update({"status": "expired"}, synchronize_session=False)
            db.commit()
        _sync_report_inventory(db)
        _sync_models(db)

def _sync_report_inventory(db):
    import csv
    path = Path(__file__).resolve().parents[3] / 'data/historical_evidence/groundsource/city_intersecting_reports.csv'
    if not path.exists():
        log.warning('Groundsource report inventory not packaged')
        return
    existing = {x[0] for x in db.query(GroundsourceReport.uuid).all()}
    with path.open(encoding='utf-8', newline='') as f:
        rows = [dict(uuid=r['uuid'],start_date=r['start_date'],end_date=r['end_date'],source_area_km2=float(r['source_area_km2']),ward_matches=int(r['ward_matches']),geometry_wkt=r['geometry']) for r in csv.DictReader(f) if r['uuid'] not in existing]
    if rows:
        db.bulk_insert_mappings(GroundsourceReport, rows); db.commit()


def _sync_models(db):
    from ..ml import model_registry
    try: md = model_registry.load_latest()["metadata"]
    except model_registry.ModelUnavailable: return
    if db.query(ModelVersion).filter_by(version=md["version"]).first(): return
    mv = ModelVersion(version=md["version"], name=md["model_name"], trained_at=datetime.fromisoformat(md["trained_at"]),
                      data_kind=md["data_kind"], experimental=md["experimental"],
                      artifact_path=f"ml/artifacts/flood_model_{md['version']}.joblib", metadata_json=md)
    db.add(mv); db.flush()
    db.add(ModelEvaluation(model_version_id=mv.id, split="test", metrics=md["metrics_test"])); db.commit()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO); init(); print("database initialised")
