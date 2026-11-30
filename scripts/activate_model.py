"""Activate a staged trusted model only after model inference and metadata checks pass.
Run with backend stopped, after backing up the database and importing matching GIS features.
"""
import hashlib, json, shutil, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.ml import model_registry
from app.ml.predict import predict

def main():
    stage=Path(sys.argv[1]).resolve(); src=stage/'artifacts'; dest=ROOT/'ml'/'artifacts'; reports=ROOT/'ml'/'reports'
    old=model_registry.ARTIFACTS; model_registry.ARTIFACTS=src; model_registry.reload()
    try:
        bundle=model_registry.load_latest(); result=predict(bundle['metadata']['feature_medians'])
        assert 0<=result['probability']<=1
        ptr=json.loads((src/'latest.json').read_text()); version=ptr['version']; name=ptr['file']
        if name!=f'flood_model_{version}.joblib': raise ValueError('Unexpected artifact name')
        if json.loads((stage/'reports'/f'metrics_{version}.json').read_text())['version']!=version: raise ValueError('Report version mismatch')
    finally: model_registry.ARTIFACTS=old; model_registry.reload()
    dest.mkdir(parents=True,exist_ok=True); reports.mkdir(parents=True,exist_ok=True)
    for file in [src/name]:
        if (dest/file.name).exists() and hashlib.sha256(file.read_bytes()).digest()!=hashlib.sha256((dest/file.name).read_bytes()).digest(): raise ValueError('Version collision')
        shutil.copy2(file,dest/file.name)
    for file in (stage/'reports').iterdir():
        if file.is_file(): shutil.copy2(file,reports/file.name)
    tmp=dest/'latest.json.activate'; tmp.write_text(json.dumps(ptr,indent=2)); tmp.replace(dest/'latest.json')
    print('Activated',version,'; restart backend. Experimental status retained.')
if __name__=='__main__':main()
