"""Verify bundled provenance checksums and corrected weather files; no downloads."""
import hashlib,json
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    prov=json.loads((ROOT/'data/research_provenance.json').read_text())
    checks=[{'path':x['path'],'match':sha(ROOT/x['path'])==x['sha256']} for x in prov['features']]
    weather=ROOT/'data/historical_evidence/multi_zone_weather'
    audit=pd.read_csv(weather/'corrected_weather_file_audit.csv'); records=[]
    for _,r in audit.iterrows():
        p=weather/'corrected_source'/r.filename
        d=pd.read_csv(p,skiprows=3); ts=pd.to_datetime(d.iloc[:,0],utc=True)
        values=d.iloc[:,1:].apply(pd.to_numeric,errors='coerce')
        assert len(d)==87672 and ts.iloc[0]==pd.Timestamp('2016-01-01',tz='UTC') and ts.iloc[-1]==pd.Timestamp('2025-12-31 23:00',tz='UTC')
        assert ts.diff().iloc[1:].eq(pd.Timedelta(hours=1)).all() and not values.isna().any().any() and values.iloc[:,-1].ge(0).all()
        records.append({'file':r.filename,'checksum_match':sha(p)==r.source_sha256,'rows':len(d)})
    assert all(x['match'] for x in checks) and all(x['checksum_match'] for x in records)
    out={'feature_checks':checks,'weather_checks':records,'unique_weather_hashes':int(audit.source_sha256.nunique()),'rainfall_series':int(audit.rainfall_series_id.nunique()),'warning':'Integrity, not authenticity or original request mapping.'}
    print(json.dumps(out,indent=2))
if __name__=='__main__':main()
