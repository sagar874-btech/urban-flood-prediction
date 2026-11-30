"""Pre-2025-only selection; 2025 is a REUSED retrospective evaluation, not a new blind test.
Target is report onset, not physical flooding. No live alerts use this artifact.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, fbeta_score, brier_score_loss, roc_auc_score
from sklearn.inspection import permutation_importance
from joblib import dump
from train_historical_reports import dataset, scores
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'ml/historical_reports_v2'; PUBLIC=ROOT/'frontend/public/research'
Y='reported_onset'

def data():
    f,w,g,a=dataset()
    extra=pd.read_csv(ROOT/'data/geojson/ward_research_features.csv')
    f=f.merge(extra,on='id',validate='many_to_one')
    f=f.merge(pd.read_csv(ROOT/'data/terrain/hydrology/ward_hydrology.csv'),on='id',validate='many_to_one')
    g=g+['mapped_drain_density_km_km2','local_relief_210m_mean','ward_area_km2','fill_depth_mean_m','flow_accumulation_p95_cells','twi_proxy_mean']
    assert not f[['date','id']].duplicated().any() and np.isfinite(f[w+g]).all().all()
    return f,w,g,a

def lr(c=1.,weight=None): return make_pipeline(StandardScaler(),LogisticRegression(C=c,class_weight=weight,max_iter=1500))
def threshold(y,p):
    return float(max(np.linspace(.01,.99,99),key=lambda z:fbeta_score(y,p>=z,beta=2,zero_division=0)))
def reliability(y,p):
    bins=[]
    for lo in np.arange(0,1,.1):
        m=(p>=lo)&(p<(lo+.1) if lo<.9 else p<=1)
        if m.any(): bins.append({'count':int(m.sum()),'mean_score':float(p[m].mean()),'report_fraction':float(np.asarray(y)[m].mean())})
    return {'bins':bins,'ece':sum(b['count']*abs(b['mean_score']-b['report_fraction']) for b in bins)/len(y)}
def boot(t,p,z):
    rng=np.random.default_rng(42); y=t[Y].to_numpy(); days=t.date.to_numpy(); unique=np.unique(days)
    groups=[np.flatnonzero(np.isin(days,unique[i:i+7])) for i in range(0,len(unique),7)]
    res=[]
    for _ in range(300):
        idx=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]); yy=y[idx]; pp=p[idx]
        if len(np.unique(yy))==2:
            res.append([average_precision_score(yy,pp),roc_auc_score(yy,pp),float(np.mean(pp[yy==1]>=z))])
    return dict(zip(['average_precision','roc_auc','recall'],np.quantile(res,[.025,.975],axis=0).T.tolist()))

def main():
    f,w,g,a=data(); tr=f[f.split=='train']; va=f[f.split=='validation']; te=f[f.split=='test']; pre=f[f.date<'2025-01-01'];
    early=tr[tr.date<='2022-12-24']; fold=tr[tr.date>='2023-01-01']
    cs=[('Seasonal LR',w[-2:],lr()),('Rainfall logistic',['rain_1d','rain_3d','rain_7d','rain_peak_1d'],lr()),('GIS only',g,lr()),('Weather LR',w,lr()),('GIS + weather LR',w+g,lr()),('GIS + weather LR weighted',w+g,lr(.1,'balanced')),('GIS + weather LR regularized',w+g,lr(.01)),('GIS + weather RF weighted',w+g,RandomForestClassifier(n_estimators=100,max_depth=5,min_samples_leaf=40,class_weight='balanced',random_state=42,n_jobs=2))]
    candidates=[]; fitted={}
    for name,cols,est in cs:
        fold_model=clone(est).fit(early[cols],early[Y]); pf=fold_model.predict_proba(fold[cols])[:,1]
        # calibrate raw scores using out-of-time 2023 predictions (sigmoid), then evaluate on 2024
        calibrator=LogisticRegression(C=1e3).fit(pf.reshape(-1,1),fold[Y])
        model=clone(est).fit(tr[cols],tr[Y]); raw=model.predict_proba(va[cols])[:,1]; pv=calibrator.predict_proba(raw.reshape(-1,1))[:,1]
        z=threshold(va[Y],pv); v=scores(va[Y],pv,z)
        v['f2']=float(fbeta_score(va[Y],pv>=z,beta=2,zero_division=0)); v['uncalibrated_brier']=float(brier_score_loss(va[Y],raw))
        candidates.append({'model':name,'features':cols,'threshold':z,'rolling_2023_ap':float(average_precision_score(fold[Y],pf)), 'validation':v})
        fitted[name]=(model,calibrator)
    # Research model selection prioritises ranking across pre-2025 years, then F2 threshold, not test metrics.
    best=max(candidates,key=lambda x:(x['rolling_2023_ap']+x['validation']['average_precision'])/2)
    model,cal=fitted[best['model']]
    def pred(m,c,frame,cols): return c.predict_proba(m.predict_proba(frame[cols])[:,1].reshape(-1,1))[:,1]
    for c in candidates:
        m,k=fitted[c['model']]; p=pred(m,k,te,c['features']); c['test']=scores(te[Y],p,c['threshold']); c['test']['f2']=float(fbeta_score(te[Y],p>=c['threshold'],beta=2,zero_division=0)); c['test']['uncalibrated_brier']=float(brier_score_loss(te[Y],m.predict_proba(te[c['features']])[:,1]))
    p=pred(model,cal,te,best['features']); z=best['threshold']
    # geographically grouped holdout by corporation; no held-out ward appears in training
    spatial=[]
    for corp in sorted(f.corporation.unique()):
        a1=tr[tr.corporation!=corp]; b=va[va.corporation==corp]
        if a1[Y].nunique()<2 or b[Y].nunique()<2: continue
        for name,cols,est in [cs[3],cs[5]]:
            m=clone(est).fit(a1[cols],a1[Y]); q=m.predict_proba(b[cols])[:,1]
            spatial.append({'heldout_corporation':corp,'model':name,'rows':len(b),'wards':int(b.id.nunique()),'ap':float(average_precision_score(b[Y],q))})
    # report extent sensitivity: alternate matching threshold, not inferred negatives or event truth
    intersections=pd.read_csv(ROOT/'data/historical_evidence/groundsource/report_ward_intersections.csv')
    intersections['date']=pd.to_datetime(intersections.start_date)
    strong=intersections[intersections.fraction_of_ward>=.05][['ward_feature_id','date']].drop_duplicates().rename(columns={'ward_feature_id':'id'}).assign(strong=1)
    alt=te[['id','date']].merge(strong,on=['id','date'],how='left').strong.fillna(0).to_numpy()
    sensitivity={'at_least_5pct_ward_intersection_positive':int(alt.sum()),'ap_against_alternate_label':float(average_precision_score(alt,p)), 'note':'Different report matching definition, not flood truth.'}
    # 7-day grouping of adjacent report onsets per ward for descriptive sensitivity only, not physical event deduplication.
    pos=f[f[Y]==1].sort_values(['id','date']).copy(); gap=pos.groupby('id').date.diff().dt.days; clusters=int((gap.isna() | (gap>7)).sum())
    # validation permutation importance (not causal).
    pi=permutation_importance(model,va[best['features']],va[Y],scoring='average_precision',n_repeats=4,random_state=42,n_jobs=2)
    report={'target':'Date-level Groundsource report onset in a monitoring ward (retrospective)', 'data_kind':'real-source weak labels; not confirmed flood/no-flood observations', 'weather':a,'selection':'Mean 2023 rolling and 2024 validation AP; F2 threshold on 2024 validation; 2025 was evaluated in prior release and is not a fresh test', 'selected_model':best['model'],'models':candidates,'test_prevalence':float(te[Y].mean()),'splits':{k:{'rows':len(v),'positive':int(v[Y].sum()),'start':str(v.date.min().date()),'end':str(v.date.max().date())} for k,v in [('train',tr),('validation',va),('test',te)]},'spatial_validation':spatial,'test_7day_block_bootstrap_95pct':boot(te,p,z),'test_reliability':reliability(te[Y],p),'label_sensitivity':sensitivity,'ward_report_onset_clusters_7day':clusters,'validation_permutation_importance':dict(zip(best['features'],map(float,pi.importances_mean))),'distinct_scores_per_test_day':{'minimum':int(pd.DataFrame({'date':te.date,'p':p}).groupby('date').p.nunique().min()),'maximum':int(pd.DataFrame({'date':te.date,'p':p}).groupby('date').p.nunique().max())},'limitations':['2025 test is reused for revision assessment; no fresh blind or external test is available.','Zeros mean no matched report, not verified no flood. Extent sensitivity and ward-date deduplication do not recover unreported events.','Reanalysis from prior local days does not establish real-time data availability; pooled weather avoids unverified neighbourhood assignments. Two rainfall series only.','Retrospective 2025 wards; eight boundary discrepancies unresolved. Static 2021 land cover and drainage maps not historical time series.','GIS features include mapped drain density, terrain relief, priority-flood fill depth, D8 accumulation and TWI proxy, and built-up fraction. These are not calibrated hydraulic capacity, floodwater depth or imperviousness. Cropped DEM limits catchment routing.','Calibration and uncertainty measure report labels only; block bootstrap assumes 7-day groups, not physical independent events.','Never used for live alerts. No verified three-hour performance.']}
    OUT.mkdir(parents=True,exist_ok=True); PUBLIC.mkdir(parents=True,exist_ok=True)
    f.to_csv(OUT/'ward_day_dataset.csv',index=False)
    result=te[['date','sample_zone','ward_name',Y]].copy(); result['report_score']=p; result['predicted_report_onset']=(p>=z).astype(int); # Publish a separately labelled location-sensitive comparator even when weather-only wins.
    gis_best=max([c for c in candidates if c['model'].startswith('GIS + weather')],key=lambda x:(x['rolling_2023_ap']+x['validation']['average_precision'])/2)
    gm,gc=fitted[gis_best['model']]; gp=pred(gm,gc,te,gis_best['features'])
    report['gis_comparator']=gis_best['model']; report['gis_comparator_distinct_scores_per_day']=int(pd.DataFrame({'date':te.date,'p':gp}).groupby('date').p.nunique().min())
    result['gis_comparator_score']=gp
    result.to_csv(OUT/'heldout_2025_predictions.csv',index=False)
    dump({'model':gm,'calibrator':gc,'features':gis_best['features'],'threshold':gis_best['threshold'],'metadata':{'target':report['target'],'model':gis_best['model'],'experimental':True}},OUT/'gis_comparator.joblib')
    dump({'model':model,'calibrator':cal,'features':best['features'],'threshold':z,'metadata':report},OUT/'historical_report_model.joblib')
    for path in [OUT/'evaluation.json',PUBLIC/'historical_reports_v2.json']: path.write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    print(json.dumps({'selected':best['model'],'test':best['test'],'validation':best['validation'],'spatial_folds':len(spatial),'score_distinction':report['distinct_scores_per_test_day']},indent=2))
if __name__=='__main__': main()
