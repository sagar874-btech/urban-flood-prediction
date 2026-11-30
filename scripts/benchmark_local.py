"""Local ASGI read-only latency smoke benchmark; no live provider requests."""
from pathlib import Path
import os,sys,tempfile,time,statistics,concurrent.futures,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
with tempfile.TemporaryDirectory() as d:
 os.environ.update(DATABASE_URL='sqlite:///'+d+'/bench.db',UPLOAD_DIR=d+'/uploads',SCHEDULER_ENABLED='false',DEMO_MODE='false')
 from fastapi.testclient import TestClient
 from app.main import app
 with TestClient(app) as c:
  def one(_):
   t=time.perf_counter();r=c.get('/api/v1/research/reports?page_size=50');assert r.status_code==200 and len(r.json()['items'])==50;return (time.perf_counter()-t)*1000
  start=time.perf_counter()
  with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:ms=list(pool.map(one,range(100)))
  report={'endpoint':'research/reports?page_size=50','requests':len(ms),'workers':4,'median_ms':statistics.median(ms),'p95_ms':sorted(ms)[94],'requests_per_second':len(ms)/(time.perf_counter()-start),'scope':'In-process TestClient, disposable SQLite, no network, not production load test'}
  print(json.dumps(report,indent=2))
