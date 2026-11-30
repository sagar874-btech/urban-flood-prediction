"""Import zones/locations from a GeoJSON FeatureCollection into the database.

  python scripts/import_geodata.py data/geojson/sample_zones.geojson --source "Name of dataset" --license "CC BY 4.0" [--real]

Each Feature needs a Polygon/MultiPolygon geometry and properties: name (required) and optionally
elevation_m, slope_deg, drain_dist_km, impervious_pct, hist_flood_freq, static_risk_class.
Pass --real only for genuine datasets; without it rows are flagged is_sample=true.
Derive the numeric attributes from a DEM / drainage / land-use layer first (see docs/dataset_sources.md)."""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from shapely.geometry import shape
from app.db.init_db import init
from app.db.session import SessionLocal
from app.models.entities import FloodRiskZone, Location

ATTRS = ("elevation_m", "slope_deg", "drain_dist_km", "impervious_pct", "hist_flood_freq")
ap = argparse.ArgumentParser(); ap.add_argument("path"); ap.add_argument("--source", required=True); ap.add_argument("--license", default="unspecified")
ap.add_argument("--strict", action="store_true", help="roll back the import if any row is invalid"); ap.add_argument("--city", default="Bengaluru"); ap.add_argument("--real", action="store_true"); ap.add_argument("--update", action="store_true", help="update attributes of existing zones with the same name"); a = ap.parse_args()

fc = json.loads(Path(a.path).read_text(encoding="utf-8"))
if fc.get("type") != "FeatureCollection": sys.exit("Expected a GeoJSON FeatureCollection (EPSG:4326, lon/lat order).")
init(seed=False)
added = skipped = 0
with SessionLocal() as db:
    for f in fc["features"]:
        name = (f.get("properties") or {}).get("name")
        try: g = shape(f["geometry"]); assert g.is_valid and g.geom_type in ("Polygon", "MultiPolygon")
        except Exception: print(f"skip: invalid geometry for {name!r}"); skipped += 1; continue
        minx, miny, maxx, maxy = g.bounds
        if not (-180 <= minx <= maxx <= 180 and -90 <= miny <= maxy <= 90): print(f"skip: coordinates out of range for {name!r}"); skipped += 1; continue
        existing = db.query(FloodRiskZone).filter_by(name=name, city=a.city).first() if name else None
        p, c = f["properties"], g.representative_point()
        if a.real and (p.get('is_sample') is not False or p.get('polygon_is_approximate') is not False or not p.get('source_url') or not p.get('attributes_source')):
            print(f"skip: missing explicit real geometry provenance for {name!r}"); skipped += 1; continue
        if existing and a.update and not existing.is_sample and not a.real:
            print(f"skip: refusing approximate attributes over reviewed geometry for {name!r}"); skipped += 1; continue
        if existing and a.update:
            loc = db.get(Location, existing.location_id)
            for k in ATTRS:
                setattr(loc, k, p.get(k))
            if not p.get('polygon_is_approximate') and a.real:
                existing.geometry = f['geometry']; existing.is_sample = False
                loc.lat, loc.lon = c.y, c.x
            elif existing.is_sample:
                existing.geometry = f['geometry']
            if p.get('static_risk_class') is not None: existing.static_risk_class = p['static_risk_class']
            loc.attributes_source = p.get("attributes_source") if a.real else f"{a.source} ({a.license})"; existing.source = f"{'approximate 3 km square' if p.get('polygon_is_approximate') else 'imported polygon'}; attributes: {a.source} ({a.license})"
            added += 1; continue
        if not name or existing: print(f"skip: missing or duplicate name {name!r} (use --update to refresh attributes)"); skipped += 1; continue
        loc = Location(name=name, city=a.city, lat=c.y, lon=c.x, attributes_source=p.get("attributes_source") if a.real else f"{a.source} ({a.license})", **{k: p.get(k) for k in ATTRS})
        db.add(loc); db.flush()
        db.add(FloodRiskZone(name=name, city=a.city, location_id=loc.id, geometry=f["geometry"], static_risk_class=p.get("static_risk_class", "unrated"),
                             is_sample=not a.real or bool(p.get("polygon_is_approximate")), source=f"{a.source} ({a.license})"))
        added += 1
    if a.strict and skipped:
        db.rollback(); sys.exit(f"Strict import rolled back: {skipped} invalid or duplicate feature(s)")
    db.commit()
print(f"imported/updated {added}, skipped {skipped}")
