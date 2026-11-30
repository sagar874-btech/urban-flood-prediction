import numpy as np
import pandas as pd
import pytest
from app.ml.features import add_rainfall_features
from app.ml.evaluate import best_threshold_f2, classification_metrics
from app.ml.train import chrono_split
from app.ml.labels import hist_flood_freq, load_events

def test_gap_breaks_rolling_window():
    times = pd.date_range('2024-01-01', periods=50, freq='h').delete(25)
    f = add_rainfall_features(pd.DataFrame({'zone_id':1,'time':times,'precip_mm':1.0}))
    assert pd.isna(f.loc[f.time == times[25], 'rain_3h'].iloc[0])
    assert pd.isna(f.loc[f.time == times[25], 'rain_24h'].iloc[0])

def test_duplicate_hours_rejected():
    with pytest.raises(ValueError, match='Duplicate'):
        add_rainfall_features(pd.DataFrame({'zone_id':[1,1],'time':['2024-01-01']*2,'precip_mm':[1,2]}))

def test_guard_separates_feature_and_target_intervals():
    tr, va, te = chrono_split(pd.DataFrame({'time':pd.date_range('2024-01-01', periods=1000, freq='h')}))
    for a,b in [(tr,va),(va,te)]:
        assert a.time.max()+pd.Timedelta(hours=3) < b.time.min()-pd.Timedelta(hours=23)

def test_threshold_search_includes_low_scores():
    assert best_threshold_f2([1,1,1,0],[.1,.2,.3,.4]) == .1

def test_average_precision_explicit():
    m=classification_metrics([0,1],[.1,.9],.5)
    assert m['average_precision']==m['pr_auc']==1

def test_history_excludes_overnight_crossing_cutoff(tmp_path):
    p=tmp_path/'events.csv';p.write_text('date,area,start_hour,end_hour\n2024-01-01,A,23,5\n2023-01-01,B,1,2\n')
    assert hist_flood_freq(load_events(p),['A','B'],pd.Timestamp('2024-01-01 20:00'),1)=={'A':0.,'B':1.}

def test_invalid_numeric_feature_is_rejected():
    from app.ml.predict import _validate, InsufficientData
    with pytest.raises(InsufficientData): _validate({'precip_mm':'not numeric'})

def test_rule_type_and_score_validated():
    from app.schemas.schemas import AlertRuleIn
    for metric, source, threshold in [('risk_score','weather_threshold',30),('rain_3h','model_prediction',30),('risk_score','model_prediction',101)]:
        with pytest.raises(ValueError): AlertRuleIn(name='Test rule',metric=metric,source_type=source,threshold=threshold,severity='High')

def test_corrupt_model_pointer(tmp_path, monkeypatch):
    from app.ml import model_registry as mr
    monkeypatch.setattr(mr,'ARTIFACTS',tmp_path)
    (tmp_path/'latest.json').write_text('invalid json')
    mr.reload()
    try:
        with pytest.raises(mr.ModelUnavailable): mr.load_latest()
    finally: mr.reload()

def test_real_data_sources_required():
    from scripts.build_training_data import validate_event_sources
    df=pd.DataFrame({'area':['Bellandur'],'start_hour':[1.0],'end_hour':[2.0],'source_url':['fixture-only'],'verified':[True]})
    validate_event_sources(df)
    with pytest.raises(ValueError): validate_event_sources(df.assign(verified=False))
    with pytest.raises(ValueError): validate_event_sources(df.assign(source_url=''))
    with pytest.raises(ValueError): validate_event_sources(df.assign(start_hour=np.nan))
    validate_event_sources(df.assign(start_hour=np.nan), allow_approximate=True)

def test_derived_zone_geojson_export():
    from scripts.build_training_data import make_zone_geojson
    df=pd.DataFrame([dict(zone_id=1,zone_name='Bellandur',lat=12.9304,lon=77.6784,elevation_m=887)])
    feature=make_zone_geojson(df)['features'][0]
    assert feature['properties']['name']=='Bellandur' and feature['properties']['polygon_is_approximate']
    assert feature['geometry']['coordinates'][0][0]==feature['geometry']['coordinates'][0][-1]
    assert 'Index' not in feature['properties']


def test_checksum_mismatch_rejected(tmp_path,monkeypatch):
    import json
    from app.ml import model_registry as mr
    (tmp_path/'fake.joblib').write_bytes(b'not a trusted artifact')
    (tmp_path/'latest.json').write_text(json.dumps({'file':'fake.joblib','version':'fixture','sha256':'0'*64}))
    monkeypatch.setattr(mr,'ARTIFACTS',tmp_path);mr.reload()
    try:
        with pytest.raises(mr.ModelUnavailable,match='checksum mismatch'):mr.load_latest()
    finally:mr.reload()
