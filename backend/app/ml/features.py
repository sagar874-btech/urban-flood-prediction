"""Feature engineering. Uses ONLY information available at prediction time (past + current hour)."""
from __future__ import annotations
import numpy as np
import pandas as pd
from .zones import STATIC_FEATURES

ROLL_WINDOWS = (1, 3, 6, 12, 24)
FEATURE_COLUMNS = (
    ["precip_mm"]
    + [f"rain_{w}h" for w in ROLL_WINDOWS]
    + ["rain_intensity_max_3h", "rain_delta_3h", "humidity", "temp_c", "hour_sin", "hour_cos", "is_monsoon"]
    + STATIC_FEATURES
)

def add_rainfall_features(df: pd.DataFrame) -> pd.DataFrame:
    """df needs: zone_id, time (hourly), precip_mm, humidity, temp_c + static columns.
    Rolling sums are backward-looking. Rows lacking a full window stay NaN (never zero-filled)."""
    df = df.copy()
    df["time"] = pd.to_datetime(df["time"])
    df = df.sort_values(["zone_id", "time"])
    if df.duplicated(["zone_id", "time"]).any():
        raise ValueError("Duplicate zone-hour records")
    # A missing hour breaks all rolling windows rather than compressing time.
    segments = df.groupby("zone_id")["time"].diff().ne(pd.Timedelta(hours=1)).cumsum()
    g = df.groupby([df["zone_id"], segments])["precip_mm"]
    for w in ROLL_WINDOWS:
        df[f"rain_{w}h"] = g.transform(lambda s, w=w: s.rolling(w, min_periods=w).sum())
    df["rain_intensity_max_3h"] = g.transform(lambda s: s.rolling(3, min_periods=3).max())
    prev3 = g.transform(lambda s: s.rolling(3, min_periods=3).sum().shift(3))
    df["rain_delta_3h"] = df["rain_3h"] - prev3
    t = pd.to_datetime(df["time"])
    df["hour_sin"] = np.sin(2 * np.pi * t.dt.hour / 24)
    df["hour_cos"] = np.cos(2 * np.pi * t.dt.hour / 24)
    df["is_monsoon"] = t.dt.month.isin([6, 7, 8, 9, 10, 11]).astype(int)
    return df

def feature_report(df: pd.DataFrame) -> dict:
    """Missing-value tracking (fraction missing per feature)."""
    return {c: round(float(df[c].isna().mean()), 4) for c in FEATURE_COLUMNS if c in df.columns}
