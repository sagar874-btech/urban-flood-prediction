"""Read-only network smoke/load verification against a running local backend.
No external alert delivery or live prediction creation; optional weather GET only.
"""
import argparse, concurrent.futures, json, statistics, time
from pathlib import Path
import httpx


def run(base, out, weather=False):
    base=base.rstrip('/')
    results=[]
    def check(name, fn):
        try:
            fn(); results.append({'check':name,'status':'PASS'})
        except Exception as e:
            results.append({'check':name,'status':'FAIL','detail':str(e)[:500]})
    with httpx.Client(base_url=base, timeout=20, trust_env=False) as c:
        def get(path, status=200):
            r=c.get(path); assert r.status_code==status, f'{path}: HTTP {r.status_code}, expected {status}'
            return r.json()
        def health():
            d=get('/api/v1/health'); assert d['database'] is True
            if d['model'].get('experimental') and not d['demo_mode']: assert d['model']['inference_enabled'] is False
        def archive():
            a=get('/api/v1/research/reports?page=1&page_size=20'); b=get('/api/v1/research/reports?page=2&page_size=20'); assert a['total']==b['total']==5476; assert len(a['items'])==len(b['items'])==20; assert not {x['uuid'] for x in a['items']} & {x['uuid'] for x in b['items']}; assert get('/api/v1/research/reports/'+a['items'][0]['uuid'])['geometry_wkt']
        def all_days():
            for date in ['2025-01-01','2025-07-01','2025-12-31']:
                d=get('/api/v1/research/day?day='+date); assert d['date']==date and len(d['items'])==12
                assert all(0<=x['report_score']<=1 and 0<=x['gis_comparator_score']<=1 for x in d['items'])
            get('/api/v1/research/day?day=2026-01-01',422)
        def safety():
            d=get('/api/v1/health')
            if not d['demo_mode']:
                assert not any(x['experimental'] for x in get('/api/v1/predictions/latest')['items'])
                assert not any(x['is_sample'] for x in get('/api/v1/incidents')['items'])
            get('/api/v1/auth/me',401)
        def schema_headers():
            r=c.get('/openapi.json'); assert r.status_code==200 and '/api/v1/research/day' in r.json()['paths']; assert r.headers['x-content-type-options']=='nosniff'; assert r.headers['x-frame-options']=='DENY'
        check('health and inference gate',health);check('inventory pagination and detail',archive);check('archived day boundaries',all_days);check('default mode and unauthenticated access',safety);check('OpenAPI and security headers',schema_headers)
        check('GIS zone collection',lambda: (get('/api/v1/flood-zones')['type']=='FeatureCollection') or (_ for _ in ()).throw(AssertionError('not FeatureCollection')))
        check('research evaluation and provenance',lambda: (bool(get('/api/v1/research/evaluation')['models']) and bool(get('/api/v1/research/provenance')['features'])) or (_ for _ in ()).throw(AssertionError('empty research metadata')))
        def request(i):
            t=time.perf_counter();r=c.get('/api/v1/research/reports?page_size=20' if i%2 else '/api/v1/health'); assert r.status_code==200; return (time.perf_counter()-t)*1000
        load={}
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool: samples=list(pool.map(request,range(120)))
            load={'requests':len(samples),'workers':8,'median_ms':round(statistics.median(samples),2),'p95_ms':round(sorted(samples)[113],2),'max_ms':round(max(samples),2)}
            results.append({'check':'120 real HTTP read requests','status':'PASS'})
        except Exception as e: results.append({'check':'120 real HTTP read requests','status':'FAIL','detail':str(e)[:500]})
        if weather:
            try:
                r=c.get('/api/v1/weather/current?lat=12.97&lon=77.59',timeout=50)
                results.append({'check':'live provider current weather','status':'PASS' if r.status_code==200 else 'BLOCKED' if r.status_code==503 else 'FAIL','detail':f'HTTP {r.status_code}'})
            except httpx.RequestError as e: results.append({'check':'live provider current weather','status':'BLOCKED','detail':type(e).__name__})
        else: results.append({'check':'live provider current weather','status':'NOT_RUN','detail':'Use --weather with internet access'})
    record={'base':base,'results':results,'load':load,'scope':'local HTTP only, not a production load test'}; out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(record,indent=2)); print(json.dumps(record,indent=2)); return 1 if any(x['status']=='FAIL' for x in results) else 3 if any(x['status']=='BLOCKED' for x in results) else 0
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--base',default='http://127.0.0.1:8000');p.add_argument('--out',type=Path,default=Path('verification_output/http.json'));p.add_argument('--weather',action='store_true');a=p.parse_args();raise SystemExit(run(a.base,a.out,a.weather))
