from pathlib import Path
import json, sqlite3
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import get_settings
from app.services import prediction_service
from scripts.backup_sqlite import copy_db
ROOT=Path(__file__).resolve().parents[2]

def test_research_inventory_and_archived_scores():
    with TestClient(app) as c:
        r=c.get('/api/v1/research/reports?page_size=20').json()
        assert r['total']==5476 and len(r['items'])==20
        assert c.get('/api/v1/research/reports/'+r['items'][0]['uuid']).json()['geometry_wkt']
        d=c.get('/api/v1/research/day?day=2025-07-01').json()
        assert len(d['items'])==12 and all(0<=x['gis_comparator_score']<=1 for x in d['items'])
        assert c.get('/api/v1/research/day?day=2026-01-01').status_code==422

def test_default_mode_hides_sample_outputs(monkeypatch):
    monkeypatch.setattr(get_settings(),'demo_mode',False)
    with TestClient(app) as c:
        assert not any(i['is_sample'] for i in c.get('/api/v1/incidents').json()['items'])
        assert not any(i['is_sample'] for i in c.get('/api/v1/analytics/flood-history').json()['items'])
        assert c.post('/api/v1/predictions',json={'lat':12.9304,'lon':77.6784}).json()['detail']['code']=='demo_disabled'
        assert not any(p['experimental'] for p in c.get('/api/v1/predictions/latest').json()['items'])

def test_historical_dataset_and_reproducible_scores():
    from joblib import load
    out=ROOT/'ml/historical_reports_v2';f=pd.read_csv(out/'ward_day_dataset.csv');t=f[f.split=='test']
    assert not f[['date','id']].duplicated().any()
    assert f[f.split=='train'].date.max()<f[f.split=='validation'].date.min()<t.date.min()
    saved=pd.read_csv(out/'heldout_2025_predictions.csv');assert len(saved)==4380
    for file,col in [('historical_report_model.joblib','report_score'),('gis_comparator.joblib','gis_comparator_score')]:
        b=load(out/file); p=b['calibrator'].predict_proba(b['model'].predict_proba(t[b['features']])[:,1].reshape(-1,1))[:,1]
        assert np.allclose(p,saved[col])
    assert saved.groupby('date').gis_comparator_score.nunique().min()>1

def test_sqlite_backup_restore(tmp_path):
    src=tmp_path/'a.db'; backup=tmp_path/'b.db'; restored=tmp_path/'c.db'
    with sqlite3.connect(src) as c:c.execute('CREATE TABLE t(v TEXT)');c.execute("INSERT INTO t VALUES ('example')")
    copy_db(src,backup); copy_db(backup,restored)
    with sqlite3.connect(restored) as c:assert c.execute('SELECT v FROM t').fetchone()==('example',)

def test_hydrology_conservation_small_grid():
    # Optional research stack; numerical check only, not external terrain accuracy.
    import pytest
    pytest.importorskip('numba');pytest.importorskip('rasterio');pytest.importorskip('geopandas')
    from scripts.derive_hydrology import routing
    dem=np.array([[4.,4.,4.],[4.,0.,4.],[4.,4.,4.]])
    fill,d,acc,s,n=routing(dem,np.ones_like(dem,dtype=bool),30.)
    assert n==9 and fill[1,1]==4 and acc[d==0].sum()==9


def test_health_distinguishes_artifact_from_enabled_inference(monkeypatch):
    monkeypatch.setattr(get_settings(),'demo_mode',False)
    with TestClient(app) as c:
        data=c.get('/api/v1/health').json()
        assert data['database'] and not data['demo_mode']
        assert data['model']['available'] and data['model']['experimental']
        assert data['model']['inference_enabled'] is False
        monkeypatch.setattr(get_settings(),'demo_mode',True)
        assert c.get('/api/v1/health').json()['model']['inference_enabled'] is True
