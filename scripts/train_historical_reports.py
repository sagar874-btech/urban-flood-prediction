"""Retrospective date-level reported-flood onset experiment; never used by live alerts."""
from pathlib import Path
import hashlib, json
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (average_precision_score, roc_auc_score, precision_score,
    recall_score, f1_score, confusion_matrix, brier_score_loss)
from joblib import dump

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
WEATHER = DATA / 'historical_evidence/multi_zone_weather/corrected_source'
OUT = ROOT / 'ml/historical_reports'
PUBLIC = ROOT / 'frontend/public/research'


def regional_weather():
    """Pool returned grid coordinates, not unverified neighbourhood names."""
    seen = set(); rain = {}; groups = {}; times = None
    expected = pd.date_range('2016-01-01', '2025-12-31 23:00', freq='h', tz='UTC')
    for p in sorted(WEATHER.glob('*.csv')):
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        if digest in seen: continue
        seen.add(digest)
        meta = pd.read_csv(p, nrows=1).iloc[0]
        d = pd.read_csv(p, skiprows=3)
        t = pd.DatetimeIndex(pd.to_datetime(d.iloc[:,0], utc=True))
        if not t.equals(expected) or int(meta.utc_offset_seconds) != 0:
            raise ValueError(f'Unexpected time grid: {p.name}')
        if not (12.7 <= meta.latitude <= 13.3 and 77.3 <= meta.longitude <= 77.9):
            raise ValueError(f'Outside Bengaluru study area: {p.name}')
        arr = d.iloc[:,1:4].to_numpy(dtype=float)
        if not np.isfinite(arr).all() or (arr[:,2] < 0).any():
            raise ValueError(f'Invalid weather values: {p.name}')
        if list(d.columns[1:4]) != ['temperature_2m (°C)', 'relative_humidity_2m (%)', 'precipitation (mm)']:
            raise ValueError(f'Unexpected weather fields: {p.name}')
        rain[hashlib.sha256(arr[:,2].tobytes()).hexdigest()] = arr[:,2]
        groups.setdefault((meta.latitude,meta.longitude), []).append(arr[:,:2])
        times = t
    if len(seen) != 12: raise ValueError(f'Expected 12 unique weather files, got {len(seen)}')
    rr = np.stack(list(rain.values()), axis=1)
    th = np.mean([np.mean(v,axis=0) for v in groups.values()],axis=0)
    # Use timestamps converted to local date, excluding incomplete edge days.
    day = times.tz_convert('Asia/Kolkata').tz_localize(None).normalize()
    h = pd.DataFrame({'rain_mean':rr.mean(axis=1),'rain_max':rr.max(axis=1),
                      'temp':th[:,0],'humidity':th[:,1]},index=day)
    g = h.groupby(level=0)
    daily = pd.DataFrame({'rain_mean':g.rain_mean.sum(),'rain_max_hour':g.rain_max.max(),
                          'temp':g.temp.mean(),'humidity':g.humidity.mean(),'hours':g.size()})
    daily = daily.asfreq('D'); daily.loc[daily.hours != 24,:] = np.nan
    # Target day D uses only weather timestamps on days before D.
    lag = daily.shift(1)
    x = pd.DataFrame({'rain_1d':lag.rain_mean,'rain_3d':lag.rain_mean.rolling(3).sum(),
        'rain_7d':lag.rain_mean.rolling(7).sum(),'rain_peak_1d':lag.rain_max_hour,
        'temp_1d':lag.temp,'humidity_1d':lag.humidity},index=daily.index)
    x['season_sin'] = np.sin(2*np.pi*x.index.dayofyear/365.25)
    x['season_cos'] = np.cos(2*np.pi*x.index.dayofyear/365.25)
    return x.dropna(), {'unique_files':len(seen),'temperature_humidity_grid_pairs':len(groups),'rainfall_series':len(rain)}


def dataset():
    w, audit = regional_weather()
    g = DATA / 'historical_evidence/groundsource'
    m = pd.read_csv(g/'monitoring_centroid_ward_reports.csv')[['sample_zone','id','ward_name','corporation','ward_id']]
    m = m.merge(pd.read_csv(DATA/'terrain/monitoring_centroid_terrain.csv')[['sample_zone','dem_elevation_m','dem_slope_deg']],on='sample_zone',validate='one_to_one')
    m = m.merge(pd.read_csv(DATA/'landcover/monitoring_landcover.csv')[['sample_zone','built_up_pct','tree_cover_pct','permanent_water_pct']],on='sample_zone',validate='one_to_one')
    m = m.merge(pd.read_csv(DATA/'geojson/sample_centroid_drain_distances.csv')[['area','nearest_mapped_drain_m']],left_on='sample_zone',right_on='area',validate='one_to_one').drop(columns='area')
    if len(m)!=12 or m.id.nunique()!=12: raise ValueError('Monitoring wards not unique')
    labels = pd.read_csv(g/'report_ward_intersections.csv',usecols=['ward_feature_id','start_date','intersection_km2'])
    labels = labels[labels.intersection_km2>0].copy()
    labels['date'] = pd.to_datetime(labels.start_date).dt.normalize()
    labels = labels[['ward_feature_id','date']].drop_duplicates().rename(columns={'ward_feature_id':'id'})
    labels['reported_onset'] = 1
    frame = w.rename_axis('date').reset_index().merge(m,how='cross').merge(labels,on=['id','date'],how='left',validate='one_to_one')
    frame['reported_onset'] = frame.reported_onset.fillna(0).astype(int)
    frame = frame[frame.date.between('2022-01-01','2025-12-31')].copy()
    frame['split'] = np.select([frame.date.le('2023-12-24'),frame.date.between('2024-01-01','2024-12-24'),frame.date.ge('2025-01-01')],['train','validation','test'],default='gap')
    frame = frame[frame.split!='gap'].reset_index(drop=True)
    weather = list(w.columns); gis=['dem_elevation_m','dem_slope_deg','built_up_pct','tree_cover_pct','permanent_water_pct','nearest_mapped_drain_m']
    if not np.isfinite(frame[weather+gis].to_numpy()).all(): raise ValueError('Missing feature values')
    return frame, weather, gis, audit


def scores(y,p,threshold):
    pred=p>=threshold; tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel()
    return {'average_precision':float(average_precision_score(y,p)), 'roc_auc':float(roc_auc_score(y,p)),
        'precision':float(precision_score(y,pred,zero_division=0)), 'recall':float(recall_score(y,pred,zero_division=0)),
        'f1':float(f1_score(y,pred,zero_division=0)), 'brier':float(brier_score_loss(y,p)),
        'confusion_matrix':dict(zip(['tn','fp','fn','tp'],map(int,[tn,fp,fn,tp])))}


def main():
    frame,w,g,audit=dataset(); splits={k:frame[frame.split==k] for k in ['train','validation','test']}
    train,val,test=(splits[k] for k in ['train','validation','test']); y='reported_onset'
    for part in splits.values():
        if part[y].nunique()!=2: raise ValueError('Missing class in split')
    candidates=[('Seasonal logistic',w[-2:],make_pipeline(StandardScaler(),LogisticRegression(max_iter=1000))),
        ('Weather logistic',w,make_pipeline(StandardScaler(),LogisticRegression(max_iter=1000))),
        ('Weather + GIS logistic',w+g,make_pipeline(StandardScaler(),LogisticRegression(max_iter=1000))),
        ('Weather + GIS random forest',w+g,RandomForestClassifier(n_estimators=150,max_depth=7,min_samples_leaf=30,random_state=42,n_jobs=2))]
    results=[]; fitted={}
    for name,cols,model in candidates:
        model.fit(train[cols],train[y]); pv=model.predict_proba(val[cols])[:,1]
        threshold=max(np.linspace(.01,.99,99),key=lambda z:f1_score(val[y],pv>=z,zero_division=0))
        results.append({'model':name,'features':cols,'threshold':float(threshold),'validation':scores(val[y],pv,threshold)})
        fitted[name]=model
    best=max(results,key=lambda x:x['validation']['average_precision'])
    # Model selection and threshold are frozen before test evaluation.
    for r in results:
        p=fitted[r['model']].predict_proba(test[r['features']])[:,1]
        r['test']=scores(test[y],p,r['threshold'])
    model=fitted[best['model']]; p=model.predict_proba(test[best['features']])[:,1]
    report={'target':'Date-level Groundsource report onset in a monitoring ward (retrospective)',
        'data_kind':'real-source weak labels; not confirmed flood/no-flood observations',
        'weather':audit,'selection':'Validation average precision; F1 threshold on validation only',
        'selected_model':best['model'],'splits':{k:{'rows':len(v),'positive':int(v[y].sum()),'start':str(v.date.min().date()),'end':str(v.date.max().date())} for k,v in splits.items()},
        'test_prevalence':float(test[y].mean()),'models':results,'sklearn_version':sklearn.__version__,
        'limitations':['Zero means no intersecting report onset, not verified absence of flooding.', 'Historical reanalysis is not a live forecast; all weather features use prior local dates.', 'Regional pooled weather avoids unconfirmed zone-to-file assignments; only two distinct rainfall series.', '2025 ward geography and later drainage mapping are retrospective; eight ward boundary differences remain unresolved, including Yelahanka.', 'WorldCover 2021 built-up fraction is not imperviousness. No spatial holdout or external validation.', 'Report polygons may overlap and multiple reports may describe the same incident; ward-days are not independent.', 'Not an operational model, not a three-hour flood forecast; never used for live alerts.']}
    OUT.mkdir(parents=True,exist_ok=True); PUBLIC.mkdir(parents=True,exist_ok=True)
    frame.to_csv(OUT/'ward_day_dataset.csv',index=False)
    predictions=test[['date','sample_zone','ward_name',y]].copy(); predictions['report_score']=p; predictions['predicted_report_onset']=(p>=best['threshold']).astype(int)
    predictions.to_csv(OUT/'heldout_2025_predictions.csv',index=False)
    dump({'model':model,'features':best['features'],'threshold':best['threshold'],'metadata':report},OUT/'historical_report_model.joblib')
    for path in [OUT/'evaluation.json',PUBLIC/'historical_reports.json']:
        path.write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    print(json.dumps({'selected':best['model'],'splits':report['splits'],'test':best['test'],'weather':audit},indent=2))

if __name__=='__main__': main()
