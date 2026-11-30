import numpy as np, pandas as pd, pytest
from app.ml.features import FEATURE_COLUMNS, add_rainfall_features
from app.ml.evaluate import classification_metrics, expected_calibration_error
from app.ml.predict import InsufficientData, categorize, predict
from app.ml.zones import STATIC_FEATURES

def _frame(precip):
    t = pd.date_range("2024-07-01", periods=len(precip), freq="h")
    d = pd.DataFrame({"zone_id": 1, "time": t, "precip_mm": precip, "humidity": 80.0, "temp_c": 24.0})
    for c in STATIC_FEATURES: d[c] = 1.0
    return d

def test_rolling_windows_are_backward_looking_and_not_zero_filled():
    f = add_rainfall_features(_frame([1.0] * 30))
    assert f["rain_24h"].iloc[:23].isna().all()          # insufficient history stays NaN
    assert f["rain_24h"].iloc[23] == 24.0 and f["rain_3h"].iloc[5] == 3.0

def test_no_future_leakage_in_features():
    a = _frame([0.0] * 29 + [5.0]); b = _frame([0.0] * 29 + [500.0])
    fa, fb = add_rainfall_features(a), add_rainfall_features(b)
    # changing the LAST hour must not alter any earlier row's features
    pd.testing.assert_frame_equal(fa.iloc[:-1][FEATURE_COLUMNS].reset_index(drop=True), fb.iloc[:-1][FEATURE_COLUMNS].reset_index(drop=True))

def test_categories():
    assert [categorize(p) for p in (0.01, 0.15, 0.4, 0.8)] == ["Low", "Moderate", "High", "Severe"]

def test_metrics_confusion_and_single_class_auc():
    m = classification_metrics([0, 0, 1, 1], [0.1, 0.6, 0.4, 0.9], 0.5)
    assert m["confusion_matrix"] == {"tn": 1, "fp": 1, "fn": 1, "tp": 1}
    assert classification_metrics([0, 0, 0], [0.1, 0.2, 0.3], 0.5)["roc_auc"] is None

def test_ece_perfect_calibration_is_small():
    rng = np.random.default_rng(0); p = rng.random(20000); y = (rng.random(20000) < p).astype(int)
    assert expected_calibration_error(y, p) < 0.02

def test_predict_refuses_missing_features():
    pytest.importorskip("joblib")
    with pytest.raises(InsufficientData):
        predict({"precip_mm": 1.0})   # raises before any fabricated output
