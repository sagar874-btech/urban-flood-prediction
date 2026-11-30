"""Supplemental research evaluation; never activates a model.
Run with documented labelled data, or explicitly select --synthetic for a demonstration.
Uses a fixed histogram-boosting learner, time-respecting folds and whole-zone holdouts.
"""
from pathlib import Path
import argparse, json, sys
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'backend'))
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression
from app.ml.features import FEATURE_COLUMNS, add_rainfall_features
from app.ml.zones import STATIC_FEATURES, ZONES
from app.ml.train import chrono_split, TARGET, GAP_HOURS
from app.ml.synthetic import simulate, add_labels
from app.ml.evaluate import classification_metrics, best_threshold_f2
from app.ml.labels import load_events, event_window

def fit_evaluate(train,val,test,cols):
    if any(len(d)==0 or d[TARGET].nunique()<2 for d in (train,val,test)):
        return {'status':'unavailable','reason':'A split lacks both classes'}, None
    model=HistGradientBoostingClassifier(max_depth=5,max_iter=120,random_state=0).fit(train[cols],train[TARGET])
    raw=model.predict_proba(val[cols])[:,1]; cal=IsotonicRegression(out_of_bounds='clip').fit(raw,val[TARGET]); threshold=best_threshold_f2(val[TARGET],cal.predict(raw))
    p=cal.predict(model.predict_proba(test[cols])[:,1]); scored=test[['time','zone_id',TARGET]].copy(); scored['p']=p
    return {'status':'ok','train_rows':len(train),'validation_rows':len(val),'test_rows':len(test),'metrics':classification_metrics(test[TARGET],p,threshold)}, scored

def block_ci(scored,threshold,n=200):
    """Calendar-day blocks preserve within-day dependence across zones. Not independent storm-level CIs."""
    scored=scored.assign(positive=scored[TARGET]==1,flag=scored.p>=threshold)
    days=scored.assign(day=scored.time.dt.floor('D'),tp=scored.positive & scored.flag,fp=~scored.positive & scored.flag).groupby('day')[['positive','tp','fp']].sum().to_numpy()
    rng=np.random.default_rng(42); estimates=[]
    for _ in range(n):
        pos,tp,fp=days[rng.integers(0,len(days),size=len(days))].sum(axis=0)
        if pos and tp+fp: estimates.append([tp/pos,tp/(tp+fp)])
    if not estimates:return None
    lo,hi=np.percentile(estimates,[2.5,97.5],axis=0)
    return {'recall':[float(lo[0]),float(hi[0])],'precision':[float(lo[1]),float(hi[1])],'replicates':len(estimates),'block':'UTC calendar day'}

def lead_time(scored,threshold,events):
    """Verified onset windows only; require three preceding hourly predictions; skip uncovered events."""
    mapping={z[1].lower():z[0] for z in ZONES}; eligible=detected=0; hours=[]
    for _,event in events.iterrows():
        start,end,approx=event_window(event); zid=mapping.get(str(event.area).lower())
        if approx or zid is None or str(event.get('verified','')).lower() not in ('true','1','yes'):continue
        rows=scored[(scored.zone_id==zid)&(scored.time>=start-pd.Timedelta(hours=3))&(scored.time<start)]
        if len(rows)!=3 or rows.time.nunique()!=3: continue
        eligible+=1; hits=rows[rows.p>=threshold]
        if len(hits):detected+=1;hours.append((start-hits.time.min()).total_seconds()/3600)
    return {'eligible_verified_events':eligible,'detected_before_onset':detected,'event_recall':detected/eligible if eligible else None,'median_lead_hours':float(np.median(hours)) if hours else None}

def main():
    ap=argparse.ArgumentParser(); mode=ap.add_mutually_exclusive_group(required=True);mode.add_argument('--data');mode.add_argument('--synthetic',action='store_true');ap.add_argument('--years',type=int,default=1);ap.add_argument('--events');ap.add_argument('--out',default='ml/reports/research_evaluation.json');ap.add_argument('--bootstrap',type=int,default=200);a=ap.parse_args()
    if a.synthetic and a.events:ap.error('Do not compare synthetic probabilities to real events')
    if a.data:
        source=Path(a.data); raw=pd.read_csv(source,parse_dates=['time']); side=source.with_suffix('.meta.json');meta=json.loads(side.read_text()) if side.exists() else {}
        kind=meta.get('data_kind','unverified_csv')
        if a.events and (kind!='real_flood_events' or meta.get('observation_coverage') is not True):ap.error('Event lead time requires documented real flood-labelled data')
    else:raw=add_labels(simulate(years=a.years));kind='synthetic'
    df=add_rainfall_features(raw).dropna(subset=FEATURE_COLUMNS+[TARGET]);
    if not df[TARGET].isin([0,1]).all():ap.error('Non-binary labels')
    train,val,test=chrono_split(df); result={'data_kind':kind,'experimental':True,'learner':'HistGradientBoosting 120 iterations','notes':'Supplemental fixed-learner experiments, not the active model. Bands are not validated severity. Zone-hours are not independent flood incidents.'}
    full, scored=fit_evaluate(train,val,test,FEATURE_COLUMNS);result['chronological']=full
    if scored is not None:
        th=full['metrics']['threshold'];result['day_block_intervals']=block_ci(scored,th,a.bootstrap)
        result['false_positive_zone_hours_per_test_calendar_day']=full['metrics']['confusion_matrix']['fp']/scored.time.dt.floor('D').nunique()
        if a.events:result['event_lead_time']=lead_time(scored,th,load_events(a.events))
    result['weather_calendar_only_ablation'],_=fit_evaluate(train,val,test,[c for c in FEATURE_COLUMNS if c not in STATIC_FEATURES and c!='rain_1h'])
    zones=np.sort(df.zone_id.unique());result['spatial_holdout']=[]
    for held in np.array_split(zones,min(3,len(zones))):
        if not len(held):continue
        r,_=fit_evaluate(train[~train.zone_id.isin(held)],val[~val.zone_id.isin(held)],test[test.zone_id.isin(held)],FEATURE_COLUMNS)
        result['spatial_holdout'].append({'held_out_zones':[int(z) for z in held],**r})
    # A second earlier temporal fold, with the same 26 h guards, is distinct from the final test.
    times=np.sort(df.time.unique()); prefix=df[df.time<times[int(.8*len(times))]-np.timedelta64(GAP_HOURS,'h')]
    tr,va,te=chrono_split(prefix);result['earlier_temporal_fold'],_=fit_evaluate(tr,va,te,FEATURE_COLUMNS)
    out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2));print('Supplemental evaluation written:',out,'; data kind:',kind)
if __name__=='__main__':main()
