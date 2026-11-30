"""Diagnostic stress testing only: deliberately perturb archived weather inputs.
No parameter updates, no new observations, no operational use."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from joblib import load
ROOT=Path(__file__).resolve().parents[1]; out=ROOT/'ml/historical_reports_v2'
d=pd.read_csv(out/'ward_day_dataset.csv'); test=d[d.split=='test']; results=[]
for file in ['historical_report_model.joblib','gis_comparator.joblib']:
    b=load(out/file); X=test[b['features']].copy(); train=d[d.split=='train'][b['features']]
    def score(x):return b['calibrator'].predict_proba(b['model'].predict_proba(x)[:,1].reshape(-1,1))[:,1]
    baseline=score(X)
    for label, multiplier in [('dry input',0),('double rainfall',2),('fivefold rainfall',5)]:
        q=X.copy(); cols=[x for x in X if x.startswith('rain_')]; q[cols]*=multiplier; p=score(q)
        assert np.isfinite(p).all() and ((p>=0)&(p<=1)).all()
        results.append({'model':file,'scenario':label,'mean_score':float(p.mean()),'mean_absolute_change':float(np.abs(p-baseline).mean()),'score_min':float(p.min()),'score_max':float(p.max()),'outside_training_feature_ranges':int(((q<train.min())|(q>train.max())).any(axis=1).sum())})
    for name in ['rain_1d','temp_1d','humidity_1d']:
        if name not in X:continue
        q=X.copy();q.loc[:,name]=np.nan
        try:
            p=score(q); status='finite scores' if np.isfinite(p).all() else 'nonfinite scores'
        except ValueError:status='rejected missing inputs'
        results.append({'model':file,'scenario':f'missing {name}','result':status})
print(json.dumps({'scope':'Artificial input perturbations; not external flood validation. Missing inputs must not be silently supplied to any operational predictor.','results':results},indent=2))
