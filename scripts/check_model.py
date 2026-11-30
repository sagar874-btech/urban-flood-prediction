"""Check the installed model without modifying it."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from app.ml.model_registry import describe, load_latest, ModelUnavailable
from app.ml.predict import predict
try:
    print(describe())
    bundle = load_latest()
    result = predict(bundle["metadata"]["feature_medians"])
    if not 0 <= result["probability"] <= 1: raise ValueError("Invalid model probability")
    print("Model inference smoke check passed (training medians, not real weather).")
except Exception as exc:
    print(exc, file=sys.stderr)
    sys.exit(1)
