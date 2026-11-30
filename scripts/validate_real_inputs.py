"""Local preflight, not a certificate of external source accuracy. Run from project root.
Requires shapely (already used by import_geodata.py). No database modifications.
"""
import argparse, csv, hashlib, json, math
from datetime import datetime, timedelta
from pathlib import Path
from shapely.geometry import shape, Point
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / 'data/geojson/sample_zones.geojson'
ATTRS = {'elevation_m': (-500, 9000), 'slope_deg': (0, 90), 'drain_dist_km': (0, 100), 'impervious_pct': (0, 100), 'hist_flood_freq': (0, 1)}
def read_geo(path):
    d = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if d.get('type') != 'FeatureCollection' or not d.get('features'): raise ValueError('Nonempty FeatureCollection required')
    return d

def validate(zones, reference=None, events=None, coverage=None):
    report = {'checks': {}, 'errors': [], 'warnings': [], 'zone_details': [], 'input_sha256': {}}
    errors = report['errors']; checks = report['checks']
    for k,p in [('zones',zones),('reference',reference),('events',events),('coverage',coverage)]:
        if p: report['input_sha256'][k] = hashlib.sha256(Path(p).read_bytes()).hexdigest()
    expected = {f['properties']['name'].lower() for f in read_geo(SAMPLE)['features']}
    seen = set(); geometries = []; source_geometries = []
    ref = None
    if reference:
        for f in read_geo(reference)['features']:
            g = shape(f['geometry']);
            if not g.is_valid or g.is_empty or g.geom_type not in ('Polygon','MultiPolygon') or not (76 < g.bounds[0] < g.bounds[2] < 79 and 11 < g.bounds[1] < g.bounds[3] < 15):
                raise ValueError('Reference contains invalid or non-Bengaluru polygon')
            source_geometries.append(g)
        ref = unary_union(source_geometries)
    else: errors.append('Independent reference boundary file missing')
    for f in read_geo(zones)['features']:
        p = f.get('properties') or {}; n = str(p.get('name','')).strip(); key = n.lower()
        if not key or key in seen: errors.append('Missing or duplicate zone name: '+n)
        seen.add(key); g = shape(f['geometry']); valid = not g.is_empty and g.is_valid and g.geom_type in ('Polygon','MultiPolygon') and (76 < g.bounds[0] < g.bounds[2] < 79 and 11 < g.bounds[1] < g.bounds[3] < 15)
        if not valid: errors.append(f'{n}: invalid geometry or coordinate extent'); continue
        geometries.append(g); sample = p.get('is_sample') is not False or p.get('polygon_is_approximate') is not False
        if sample: errors.append(f'{n}: illustrative zone cannot pass real-layer preflight')
        for k,(lo,hi) in ATTRS.items():
            v = p.get(k)
            if not isinstance(v,(int,float)) or isinstance(v,bool) or not math.isfinite(v) or not lo <= v <= hi: errors.append(f'{n}: invalid or missing {k}')
        fraction = g.intersection(ref).area / g.area if ref is not None else None
        if fraction is not None and fraction < .95: errors.append(f'{n}: less than 95% inside reference extent')
        if not p.get('source_url'): errors.append(f'{n}: missing source_url provenance')
        if not p.get('attributes_source'): errors.append(f'{n}: missing terrain attribute provenance')
        report['zone_details'].append({'name':n,'geometry_valid':valid,'illustrative':sample,'reference_overlap_fraction_approx':fraction})
    if seen != expected: errors.append('Zone names differ from the 12 monitored neighbourhoods')
    checks['zone_count'] = len(seen)
    checks['valid_geometry_count'] = len(geometries)
    checks['overlapping_zone_pairs'] = sum(a.intersection(b).area > 1e-10 for i,a in enumerate(geometries) for b in geometries[i+1:])
    if checks['overlapping_zone_pairs']: errors.append('Zone polygons overlap; resolve assignment ambiguity before operational use')
    def read_rows(path):
        with open(path,encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
    def verified(r): return str(r.get('verified','')).lower().strip() in ('true','1','yes') and str(r.get('source_url','')).startswith(('https://','http://'))
    intervals = {}; accepted = 0; covered_events = 0
    if coverage:
        for i,r in enumerate(read_rows(coverage),2):
            try:
                area=r['area'].strip().lower(); s=datetime.fromisoformat(r['start_ist']); e=datetime.fromisoformat(r['end_ist'])
                if area not in expected or not verified(r) or s.tzinfo or e.tzinfo or e<=s: raise ValueError()
                intervals.setdefault(area,[]).append((s,e))
            except (ValueError,KeyError,TypeError): errors.append(f'Coverage row {i}: invalid, unverified, or not naive IST')
    else: errors.append('Verified observation coverage file missing')
    if events:
        keys=set()
        for i,r in enumerate(read_rows(events),2):
            try:
                area=r['area'].strip().lower(); day=datetime.strptime(r['date'],'%Y-%m-%d'); sh=float(r['start_hour']); eh=float(r['end_hour']);
                if area not in expected or not verified(r) or not 0<=sh<24 or not 0<=eh<=24 or sh==eh: raise ValueError()
                s=day+timedelta(hours=sh); e=day+timedelta(hours=eh)
                if e<s: e+=timedelta(days=1)
                key=(area,s,e)
                if key in keys: raise ValueError()
                keys.add(key); accepted+=1
                if any(a<=s and b>=e for a,b in intervals.get(area,[])): covered_events+=1
                else: errors.append(f'Event row {i}: event interval not fully covered by one observation interval')
            except (ValueError,KeyError,TypeError,OverflowError): errors.append(f'Event row {i}: invalid, duplicate, unverified or missing exact hours')
    else: errors.append('Verified events file missing')
    checks['accepted_event_rows']=accepted; checks['covered_event_rows']=covered_events; checks['coverage_intervals']=sum(map(len,intervals.values()))
    if not accepted: errors.append('No accepted timed flood events')
    if not intervals: errors.append('No accepted observation intervals')
    report['status']='BLOCKED' if errors else 'STRUCTURAL_CHECKS_PASS_SOURCE_REVIEW_REQUIRED'
    report['limitations']='Geometry overlap uses geographic-coordinate area as an approximate screening ratio. Source authenticity, observation completeness, reference vintage, DEM/drainage/land-cover accuracy and model performance require independent review. A pass is not certification.'
    return report

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--zones',default=str(SAMPLE)); ap.add_argument('--reference'); ap.add_argument('--events'); ap.add_argument('--coverage'); ap.add_argument('--out',default='data/real_input_validation.json'); a=ap.parse_args()
    try: report=validate(a.zones,a.reference,a.events,a.coverage)
    except Exception as exc: report={'status':'BLOCKED','errors':[str(exc)]}
    Path(a.out).parent.mkdir(parents=True,exist_ok=True); Path(a.out).write_text(json.dumps(report,indent=2),encoding='utf-8'); print(json.dumps(report,indent=2)); return int(report['status']=='BLOCKED')
if __name__=='__main__': raise SystemExit(main())
