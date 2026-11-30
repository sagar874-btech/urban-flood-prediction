"""Verify bundled historical report evaluation, without retraining or modifying live model."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from joblib import load
from sklearn.metrics import average_precision_score
from train_historical_reports import dataset
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'ml/historical_reports'
f,w,g,a=dataset()
assert len(f)==17364 and f[['date','id']].duplicated().sum()==0
assert a['unique_files']==12 and a['rainfall_series']==2
assert f[f.split=='train'].date.max()<f[f.split=='validation'].date.min()<f[f.split=='test'].date.min()
assert f[f.split=='test'].date.min()==pd.Timestamp('2025-01-01')
b=load(OUT/'historical_report_model.joblib')
r=json.loads((OUT/'evaluation.json').read_text())
assert r==json.loads((ROOT/'frontend/public/research/historical_reports.json').read_text())
t=f[f.split=='test']; p=b['model'].predict_proba(t[b['features']])[:,1]
saved=pd.read_csv(OUT/'heldout_2025_predictions.csv')
assert np.allclose(p,saved.report_score.to_numpy())
assert np.array_equal(t.reported_onset.to_numpy(),saved.reported_onset.to_numpy())
assert np.isclose(average_precision_score(t.reported_onset,p),next(m['test']['average_precision'] for m in r['models'] if m['model']==r['selected_model']))
assert json.loads((ROOT/'ml/artifacts/latest.json').read_text())['version'] != 'historical_report_model'
print('Historical dataset, chronological splits, predictions and dashboard evaluation verified.')
