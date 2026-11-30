"""Loads the latest trained artifact. Never fabricates a model."""
from __future__ import annotations
import json
from functools import lru_cache
from pathlib import Path
import joblib
import math
import hashlib
from .features import FEATURE_COLUMNS

ARTIFACTS = Path(__file__).resolve().parents[3] / "ml" / "artifacts"

class ModelUnavailable(RuntimeError):
    """Raised when no trained artifact exists. API maps this to an explicit 'unavailable' response."""

def load_latest(_cache_key: str = "") -> dict:
    ptr = ARTIFACTS / "latest.json"
    try:
        st = ptr.stat()
        return _load_latest(str(ptr), st.st_mtime_ns, st.st_size)
    except FileNotFoundError as e:
        raise ModelUnavailable("No trained model found. Run scripts/check_model.py") from e

@lru_cache(maxsize=1)
def _load_latest(pointer_path, mtime, size) -> dict:
    ptr = ARTIFACTS / "latest.json"
    if not ptr.exists():
        raise ModelUnavailable("No trained model found. Run: python scripts/train_model.py")
    try:
        info = json.loads(ptr.read_text())
        path = ARTIFACTS / info["file"]
        if path.resolve().parent != ARTIFACTS.resolve() or not path.is_file():
            raise ValueError("Invalid model pointer")
        if info.get("sha256") and hashlib.sha256(path.read_bytes()).hexdigest() != info["sha256"]:
            raise ValueError("Artifact checksum mismatch")
        # Joblib is a pickle format. Load only artifacts built by the trusted project team.
        model = joblib.load(path)
        if not all(k in model for k in ("model", "calibrator", "features", "threshold", "metadata")):
            raise ValueError("Invalid model bundle")
        if list(model['features']) != FEATURE_COLUMNS or list(model['metadata'].get('features', [])) != FEATURE_COLUMNS:
            raise ValueError('Feature schema mismatch')
        if model['metadata'].get('version') != info.get('version'):
            raise ValueError('Model version mismatch')
        if not math.isfinite(float(model['threshold'])) or not 0 <= float(model['threshold']) <= 1:
            raise ValueError('Invalid threshold')
        if not callable(getattr(model['model'], 'predict_proba', None)) or not callable(getattr(model['calibrator'], 'predict', None)):
            raise ValueError('Invalid estimator')
        return model
    except Exception as e:  # e.g. artifact saved by a different scikit-learn version
        raise ModelUnavailable(f"Model file could not be loaded ({type(e).__name__}: {str(e)[:180]}). Run scripts/check_model.py; retrain with the original training data if necessary") from e

def reload() -> None:
    _load_latest.cache_clear()

def describe() -> dict:
    b = load_latest()
    md = b["metadata"]
    return {k: md[k] for k in ("version", "model_name", "trained_at", "data_kind", "experimental", "target", "threshold")}
