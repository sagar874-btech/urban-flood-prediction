"""Reacquire weather with traceable request-to-file mapping. Requires internet.
Does not alter existing datasets or retrain any model. Use provider free tier responsibly.
"""
import argparse,hashlib,io,json,time
from pathlib import Path
from datetime import datetime,timezone
import httpx,pandas as pd
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'verification_output/named_weather');p.add_argument('--zone',help='Optional one zone, e.g. Bellandur');a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
manifest=pd.read_csv(ROOT/'data/historical_evidence/multi_zone_weather/corrected_download_manifest.csv');results=[]
if a.zone:manifest=manifest[manifest.zone.str.casefold()==a.zone.casefold()]
if manifest.empty:raise SystemExit('Unknown zone')
with httpx.Client(timeout=120,follow_redirects=False) as c:
    for r in manifest.itertuples():
        try:
            response=c.get(r.url);response.raise_for_status(); raw=response.content
            meta=pd.read_csv(io.BytesIO(raw),nrows=1).iloc[0];d=pd.read_csv(io.BytesIO(raw),skiprows=3);ts=pd.to_datetime(d.iloc[:,0],utc=True);v=d.iloc[:,1:].apply(pd.to_numeric,errors='coerce');assert len(d)==87672 and ts.iloc[0]==pd.Timestamp('2016-01-01',tz='UTC') and ts.iloc[-1]==pd.Timestamp('2025-12-31 23:00',tz='UTC') and ts.diff().iloc[1:].eq(pd.Timedelta(hours=1)).all() and not v.isna().any().any() and v.iloc[:,-1].ge(0).all()
            (a.output/r.save_as).write_bytes(raw);results.append({'zone':r.zone,'requested_latitude':r.latitude,'requested_longitude':r.longitude,'returned_latitude':float(meta.latitude),'returned_longitude':float(meta.longitude),'returned_elevation_m':float(meta.elevation),'url':r.url,'retrieved_utc':datetime.now(timezone.utc).isoformat(),'file':r.save_as,'sha256':hashlib.sha256(raw).hexdigest(),'status':'PASS'}); print(r.zone,'PASS')
        except Exception as e:results.append({'zone':r.zone,'url':r.url,'status':'FAILED','detail':str(e)[:500]});print(r.zone,'FAILED',type(e).__name__)
        (a.output/'manifest.json').write_text(json.dumps(results,indent=2));time.sleep(1)
raise SystemExit(0 if all(x['status']=='PASS' for x in results) else 1)
