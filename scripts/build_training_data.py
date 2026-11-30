"""Build a training set from REAL data (run on a machine with internet). Output: data/processed/training_data.csv (+ .meta.json, zones_real.geojson)

  python scripts/build_training_data.py --events data/events.csv --coverage data/observation_coverage.csv  # real flood events as labels (recommended)
  python scripts/build_training_data.py --rain-threshold-3h 30            # no events: heavy-rain NOWCAST labels (not floods)

Data sources (all free, no key): Open-Meteo archive (hourly rainfall/humidity/temperature, ERA5-family reanalysis),
Open-Meteo elevation API (Copernicus DEM ~90 m), OpenStreetMap via Overpass (waterways/lakes and built-up land use).
Downloads are cached in data/raw/ so re-runs are fast and polite. NOT VERIFIED from the build sandbox (no network)."""
import argparse, json, math, sys, time
from datetime import date, timedelta
from pathlib import Path
import httpx, pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))
from app.ml.labels import apply_observation_coverage, hist_flood_freq, label_events, label_rain_exceedance, load_events
from app.ml.zones import ZONE_COLUMNS, ZONES
from app.services.gis_service import haversine_km, square_polygon
from shapely.geometry import shape
from scripts.validate_real_inputs import validate, read_geo

RAW, PROC = ROOT / "data" / "raw", ROOT / "data" / "processed"
UA = {"User-Agent": "floodwatch-ai-student-project/0.1"}
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
ELEV = "https://api.open-meteo.com/v1/elevation"
OVERPASS = "https://overpass-api.de/api/interpreter"

def cached(name, fn):
    p = RAW / name
    if p.exists(): return json.loads(p.read_text())
    data = fn(); p.write_text(json.dumps(data)); return data

def http(method, url, retries=5, **kw):
    for i in range(retries):
        try:
            r = httpx.request(method, url, timeout=90, headers=UA, **kw)
            if r.status_code in (429, 502, 503, 504): raise RuntimeError(f"HTTP {r.status_code}")
            r.raise_for_status(); return r.json()
        except Exception as e:
            wait = 5 * 2 ** i; print(f"  retry {i + 1}/{retries} after {type(e).__name__}: {e} (sleep {wait}s)"); time.sleep(wait)
    sys.exit(f"Giving up on {url}. Check your internet / try again later (rate limits reset hourly).")

def hourly(lat, lon, start: date, end: date):
    frames = []
    for y in range(start.year, end.year + 1):
        s, e = max(start, date(y, 1, 1)), min(end, date(y, 12, 31))
        d = cached(f"wx_{lat:.4f}_{lon:.4f}_{s}_{e}.json", lambda: http("GET", ARCHIVE, params={
            "latitude": lat, "longitude": lon, "start_date": str(s), "end_date": str(e), "timezone": "UTC",
            "hourly": "precipitation,relative_humidity_2m,temperature_2m"}))
        h = d["hourly"]; frames.append(pd.DataFrame({"time": pd.to_datetime(h["time"]), "precip_mm": h["precipitation"],
                                                      "humidity": h["relative_humidity_2m"], "temp_c": h["temperature_2m"]}))
        time.sleep(0.6)
    return pd.concat(frames, ignore_index=True)

def elevation_and_slope(lat, lon, step=0.005):
    pts = [(lat, lon), (lat, lon + step), (lat, lon - step), (lat + step, lon), (lat - step, lon)]
    d = cached(f"elev_{lat:.4f}_{lon:.4f}.json", lambda: http("GET", ELEV, params={
        "latitude": ",".join(f"{p[0]:.5f}" for p in pts), "longitude": ",".join(f"{p[1]:.5f}" for p in pts)}))
    c, e, w, n, s = d["elevation"]
    dx = (e - w) / (2 * step * 111320 * math.cos(math.radians(lat))); dy = (n - s) / (2 * step * 110574)
    return float(c), math.degrees(math.atan(math.hypot(dx, dy)))

def osm_features(lat, lon, water_radius=4000, urban_radius=1000):
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union
    q = (f'[out:json][timeout:90];(way["waterway"~"river|stream|canal|drain"](around:{water_radius},{lat},{lon});'
         f'way["natural"="water"](around:{water_radius},{lat},{lon});way["landuse"~"residential|commercial|industrial|retail"](around:{urban_radius},{lat},{lon}););out geom;')
    d = cached(f"osm_{lat:.4f}_{lon:.4f}.json", lambda: http("POST", OVERPASS, data={"data": q}))
    dmin, polys = float(water_radius) / 1000, []
    kx, ky = 111320 * math.cos(math.radians(lat)), 110574
    for el in d.get("elements", []):
        geom, tags = el.get("geometry", []), el.get("tags", {})
        if "waterway" in tags or tags.get("natural") == "water":
            for g in geom: dmin = min(dmin, haversine_km(lat, lon, g["lat"], g["lon"]))  # nearest vertex (approximation)
        elif "landuse" in tags and len(geom) >= 4:
            try: polys.append(Polygon([((g["lon"] - lon) * kx, (g["lat"] - lat) * ky) for g in geom]).buffer(0))
            except Exception: pass
    circle = Point(0, 0).buffer(urban_radius)
    built = unary_union(polys).intersection(circle).area / circle.area if polys else 0.0
    return dmin, 100 * built, len(d.get("elements", []))

def validate_event_sources(events, allow_approximate=False):
    """Check documented inputs, not independent authenticity of a source."""
    if events.empty: raise ValueError("No flood records supplied; use the separate rain-nowcast mode")
    if not {"verified", "source_url"}.issubset(events.columns):
        raise ValueError("Flood events require verified and source_url columns")
    if not events["verified"].astype(str).str.lower().str.strip().isin(["true", "1", "yes"]).all():
        raise ValueError("Unverified events must be reviewed before use")
    if not events["source_url"].fillna("").astype(str).str.strip().ne("").all():
        raise ValueError("Every event requires a source reference")
    valid_zones = {z[1].lower() for z in ZONES}
    if not events["area"].str.lower().isin(valid_zones).all():
        raise ValueError("Event area must match a monitored zone")
    if not allow_approximate and events[["start_hour", "end_hour"]].isna().any().any():
        raise ValueError("Event times required for primary evaluation; --allow-approximate-events is exploratory only")


def make_zone_geojson(zdf):
    return {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": square_polygon(r.lat, r.lon),
          "properties": {k: (None if pd.isna(v) else v) for k, v in r._asdict().items() if k not in ("lat", "lon", "zone_id", "zone_name")} | {
              "name": r.zone_name, "polygon_is_approximate": True, "static_risk_class": "unrated"}} for r in zdf.itertuples(index=False)]}


def reviewed_zones(path):
    """Use the same representative point and static attributes as the GIS importer."""
    features = {f['properties']['name'].strip().lower(): f for f in read_geo(path)['features']}
    rows = []
    for z in ZONES:
        m = dict(zip(ZONE_COLUMNS, z))
        f = features[m['zone_name'].lower()]
        point = shape(f['geometry']).representative_point()
        m.update(lat=point.y, lon=point.x)
        m.update({k: f['properties'][k] for k in ('elevation_m','slope_deg','drain_dist_km','impervious_pct')})
        rows.append(m)
    return rows, features


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", help="CSV of real flood events (see docs/real_data_guide.md)")
    ap.add_argument("--coverage", help="CSV of continuous, verified flood observation intervals (required with --events)")
    ap.add_argument("--zones", help="Reviewed real zone GeoJSON (required for flood training)")
    ap.add_argument("--reference", help="Independent boundary GeoJSON")
    ap.add_argument("--source-reviewed", action="store_true", help="Confirm independent review of sources, coverage and terrain accuracy")
    ap.add_argument("--years", type=int, default=10); ap.add_argument("--end", help="YYYY-MM-DD (default: 3 days ago)")
    ap.add_argument("--rain-threshold-3h", type=float, default=30.0); ap.add_argument("--horizon", type=int, default=3)
    a = ap.parse_args()
    if a.horizon != 3: ap.error("This model requires a 3-hour horizon")
    if a.events:
        if not all((a.coverage, a.zones, a.reference, a.source_reviewed)):
            ap.error("Flood training requires --events, --coverage, --zones, --reference and --source-reviewed after independent source review")
        preflight = validate(a.zones, a.reference, a.events, a.coverage)
        if preflight['status'] == 'BLOCKED':
            ap.error("Real input checks failed: " + '; '.join(preflight['errors']))
        if preflight['checks']['overlapping_zone_pairs']:
            ap.error("Resolve overlapping zone boundaries before flood training")
        zone_inputs, reviewed = reviewed_zones(a.zones)
    else:
        if a.zones or a.reference or a.source_reviewed:
            ap.error("Reviewed flood GIS inputs require --events and --coverage")
        zone_inputs = [dict(zip(ZONE_COLUMNS,z)) for z in ZONES]
        reviewed = None
        preflight = None
    RAW.mkdir(parents=True, exist_ok=True); PROC.mkdir(parents=True, exist_ok=True)
    end = date.fromisoformat(a.end) if a.end else date.today() - timedelta(days=3)
    start = date(end.year - a.years, end.month, 1)
    events = load_events(a.events) if a.events else None
    if events is not None:
        validate_event_sources(events, False)
        if not a.coverage: ap.error("--events requires --coverage: unreported hours are not known negatives")
        coverage = pd.read_csv(a.coverage)
        if coverage.empty: ap.error("Observation coverage is empty")
    elif a.coverage: ap.error("--coverage requires --events")
    print(f"period {start} -> {end}; labels: {'REAL EVENTS (' + str(len(events)) + ')' if events is not None else 'heavy-rain nowcast'}")

    frames, zrows = [], []
    for m in zone_inputs:
        name = m['zone_name']; print(f"[{name}] downloading...")
        if reviewed is not None:
            elev, slope, drain, built = (m[k] for k in ('elevation_m','slope_deg','drain_dist_km','impervious_pct'))
        else:
            elev, slope = elevation_and_slope(m['lat'], m['lon'])
            drain, built, n_osm = osm_features(m['lat'], m['lon'])
            if n_osm == 0: raise RuntimeError(f"No OSM features returned for {name}; cannot derive reliable attributes")
        df = hourly(m["lat"], m["lon"], start, end); df["zone_id"], df["zone_name"] = m["zone_id"], name
        frames.append(df); zrows.append({**m, "elevation_m": round(elev, 1), "slope_deg": round(slope, 2),
                                          "drain_dist_km": round(drain, 2), "impervious_pct": round(built, 1)})
    data = pd.concat(frames, ignore_index=True).sort_values(["zone_id", "time"]).reset_index(drop=True)
    zdf = pd.DataFrame(zrows)

    if events is not None:
        data["flood_next_3h"], rep = label_events(data, events, a.horizon)
        data["flood_next_3h"] = apply_observation_coverage(data, data["flood_next_3h"], coverage, a.horizon)
        if not data["flood_next_3h"].eq(1).any(): raise ValueError("No positive labels inside observation coverage")
        cutoff = data["time"].min()
        years = max((cutoff - events["date"].min()).days / 365.25, 1.0)
        freq = hist_flood_freq(events, list(zdf.zone_name), cutoff, years)
        kind, dkind = "flood_events", "real_flood_events"
        target = f"Reported flood/waterlogging event in the zone within the next {a.horizon} hours"
        notes = [f"{rep['matched']}/{rep['events']} events matched; approximate timing for {rep['approximate_timing']}",
                 f"hist_flood_freq computed only from events before {cutoff.date()} (before the entire modelling period) to avoid leakage"]
        if rep["unmatched_areas"]: print("  WARNING unmatched areas (not one of the 12 zones):", rep["unmatched_areas"])
        print("  event report:", rep)
    else:
        data["flood_next_3h"] = label_rain_exceedance(data, a.rain_threshold_3h, a.horizon)
        freq = {n: 0.0 for n in zdf.zone_name}
        kind, dkind = "heavy_rain_nowcast", "real_rain_exceedance"
        target = f"Rain total >= {a.rain_threshold_3h:g} mm in the zone within the next {a.horizon} hours (heavy-rain nowcast; NOT a flood label)"
        notes = ["No flood-event labels supplied: this predicts imminent heavy rain from recent rainfall only.",
                 "hist_flood_freq is 0 for all zones (no event data)."]
    if events is not None: notes.append("Event verification is asserted by the data provider; only documented observation intervals are evaluated; completeness is asserted by the provider.")
    notes.append("Rainfall is reanalysis (coarse grid); local cloudbursts and gauge extremes are under-represented.")
    zdf["hist_flood_freq"] = zdf.zone_name.map(freq).round(4)
    out = data.merge(zdf[["zone_id", "elevation_m", "slope_deg", "drain_dist_km", "impervious_pct", "hist_flood_freq"]], on="zone_id")
    labelled = out["flood_next_3h"].notna()
    # Retain weather-only rows for rolling feature construction; train.py drops unknown targets afterwards.
    out[["time", "zone_id", "precip_mm", "humidity", "temp_c", "elevation_m", "slope_deg", "drain_dist_km", "impervious_pct",
         "hist_flood_freq", "flood_next_3h"]].to_csv(PROC / "training_data.csv", index=False)
    meta = {"data_kind": dkind, "label_kind": kind, "target_description": target, "notes": " | ".join(notes),
            "history_cutoff": str(cutoff) if events is not None else None,
            "period": [str(start), str(end)], "rows": int(len(out)), "labelled_rows": int(labelled.sum()), "observation_coverage": bool(events is not None), "positives": int(out.flood_next_3h.sum()),
            "sources": ["Open-Meteo archive (CC BY 4.0)", "Open-Meteo elevation (Copernicus DEM)", "OpenStreetMap contributors (ODbL) via Overpass"]}
    if reviewed is not None:
        meta['input_preflight'] = preflight
        meta['source_review_asserted'] = True
        meta['sources'] = ['Open-Meteo archive (CC BY 4.0)', 'Reviewed input GIS attributes (see zone properties and input hashes)']
        gj = {'type':'FeatureCollection','features':[]}
        for r in zdf.itertuples(index=False):
            f = reviewed[r.zone_name.lower()]
            props = dict(f['properties'])
            props.update(name=r.zone_name, is_sample=False, polygon_is_approximate=False, static_risk_class='unrated')
            props.update({k:float(getattr(r,k)) for k in ('elevation_m','slope_deg','drain_dist_km','impervious_pct','hist_flood_freq')})
            gj['features'].append({'type':'Feature','geometry':f['geometry'],'properties':props})
    else:
        gj = make_zone_geojson(zdf)
    (PROC / "training_data.meta.json").write_text(json.dumps(meta, indent=2))
    (PROC / "zones_real.geojson").write_text(json.dumps(gj, indent=1))
    print(f"\nrows {len(out):,}, positives {int(out.flood_next_3h.sum()):,} ({out.flood_next_3h.mean():.2%})")
    print("Next:\n  python scripts\\train_model.py --data data\\processed\\training_data.csv\n"
          "  python scripts\\import_geodata.py data\\processed\\zones_real.geojson --update --real --source \"Open-Meteo DEM + OSM\" --license \"CC BY 4.0 / ODbL\"")

if __name__ == "__main__":
    main()
