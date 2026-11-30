from pathlib import Path
import numpy as np,pandas as pd,json
from joblib import load
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'ml/historical_reports_v2';f=pd.read_csv(out/'ward_day_dataset.csv');t=f[f.split=='test'];s=pd.read_csv(out/'heldout_2025_predictions.csv')
assert len(s)==4380 and not f[['id','date']].duplicated().any()
for file,col in [('historical_report_model.joblib','report_score'),('gis_comparator.joblib','gis_comparator_score')]:
 b=load(out/file);p=b['calibrator'].predict_proba(b['model'].predict_proba(t[b['features']])[:,1].reshape(-1,1))[:,1];assert np.allclose(p,s[col])
assert json.loads((out/'evaluation.json').read_text())==json.loads((ROOT/'frontend/public/research/historical_reports_v2.json').read_text())
print('Saved research scores reproduced; independent of operational model.')
