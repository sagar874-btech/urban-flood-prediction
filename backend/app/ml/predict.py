"""Inference: validates inputs, applies the saved model, returns score + category + factors.
Raises ModelUnavailable / InsufficientData instead of returning invented values."""
from __future__ import annotations
import numpy as np
import pandas as pd
from .features import FEATURE_COLUMNS
from .model_registry import ModelUnavailable, load_latest

class InsufficientData(ValueError):
    def __init__(self, missing): super().__init__(f"Missing or invalid features: {sorted(missing)}"); self.missing = missing

# Operational bands on calibrated probability. Chosen for UI communication, NOT clinically/officially validated.
BANDS = [(0.60, "Severe"), (0.30, "High"), (0.10, "Moderate"), (0.0, "Low")]

def categorize(p: float) -> str:
    return next(label for cut, label in BANDS if p >= cut)

def _validate(features: dict) -> pd.DataFrame:
    bad = []
    for c in FEATURE_COLUMNS:
        try:
            if not np.isfinite(float(features[c])): bad.append(c)
        except (TypeError, ValueError, KeyError, OverflowError):
            bad.append(c)
    if bad: raise InsufficientData(bad)
    return pd.DataFrame([{c: float(features[c]) for c in FEATURE_COLUMNS}])

def _prob(bundle, X: pd.DataFrame) -> np.ndarray:
    return bundle["calibrator"].predict(bundle["model"].predict_proba(X)[:, 1])

def predict(features: dict) -> dict:
    bundle = load_latest()
    md = bundle["metadata"]
    # All models are experimental until independent operational validation.
    experimental = True
    X = _validate(features)
    p = float(_prob(bundle, X)[0])
    # Occlusion-style contributions: change in probability when a feature is replaced by its training median.
    meds = md["feature_medians"]
    rows = []
    for c in FEATURE_COLUMNS:
        Xc = X.copy(); Xc[c] = meds[c]; rows.append(Xc)
    deltas = p - _prob(bundle, pd.concat(rows, ignore_index=True))
    factors = sorted(({"feature": c, "value": float(X[c].iloc[0]), "contribution": float(d)}
                      for c, d in zip(FEATURE_COLUMNS, deltas)), key=lambda f: -abs(f["contribution"]))[:6]
    return {
        "status": "ok", "kind": "experimental_model_prediction" if experimental else "model_prediction",
        "probability": p, "risk_score": round(p * 100, 1), "category": categorize(p),
        "flag": p >= bundle["threshold"], "horizon_hours": 3,
        "uncertainty": {"calibrated": True, "expected_calibration_error_test": md["metrics_test"]["ece"],
                        "note": "Calibration measured on held-out data of the training distribution only."},
        "factors": factors, "model_version": md["version"], "model_name": md["model_name"],
        "experimental": experimental,
        "label_kind": md.get("label_kind", "unknown"),
        "disclaimer": ("Trained on SYNTHETIC data - demonstration only." if md.get("data_kind") == "synthetic"
                       else "Estimates the chance of imminent heavy rain from recent rainfall - NOT a validated flood prediction; not an official warning."
                       if md.get("label_kind") == "heavy_rain_nowcast"
                       else "Experimental statistical estimate; not operationally validated or an official warning."),
    }
