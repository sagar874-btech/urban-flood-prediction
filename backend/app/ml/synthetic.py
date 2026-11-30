"""SYNTHETIC training data generator. These are NOT real flood observations.

No labeled public per-zone hourly flood dataset for Bengaluru was available. To exercise the
full pipeline, hourly rainfall is simulated and flood labels are derived from a hidden
physical-style rule plus noise. Metrics measured on this data show whether the pipeline can
recover that rule; they say NOTHING about real-world flood forecasting skill.

Label: a flood/waterlogging event occurs in the zone within the NEXT 3 hours (t+1..t+3).
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from .zones import ZONES, ZONE_COLUMNS

def simulate(start="2023-01-01", years=3, seed=42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, periods=24 * 365 * years, freq="h")
    n = len(idx)
    month = idx.month.values
    start_p = np.where(np.isin(month, [6, 7, 8, 9, 10, 11]), 0.030, 0.006)
    storm = np.zeros(n)
    i = 0
    while i < n:
        if rng.random() < start_p[i]:
            dur = int(rng.integers(1, 9))
            peak = rng.gamma(2.0, 6.0)  # mm/h
            shape = np.sin(np.linspace(0.1, np.pi - 0.1, dur + 1))
            end = min(n, i + dur + 1)
            storm[i:end] += (peak * shape)[: end - i]
            i += dur
        i += 1
    frames = []
    for z in ZONES:
        meta = dict(zip(ZONE_COLUMNS, z))
        local = storm * rng.lognormal(0, 0.25, n)
        humidity = np.clip(60 + 9 * np.sqrt(local) + rng.normal(0, 6, n), 30, 100)
        temp = 26 + 4 * np.sin((idx.hour.values - 9) / 24 * 2 * np.pi) - 0.4 * np.sqrt(local) + rng.normal(0, 0.8, n)
        frames.append(pd.DataFrame({**meta, "time": idx, "precip_mm": local, "humidity": humidity, "temp_c": temp}))
    return pd.concat(frames, ignore_index=True)

def add_labels(df: pd.DataFrame, seed=7) -> pd.DataFrame:
    """Hidden labelling rule (documented in docs/model_card.md)."""
    rng = np.random.default_rng(seed)
    df = df.sort_values(["zone_id", "time"]).reset_index(drop=True)
    g = df.groupby("zone_id")["precip_mm"]
    r3 = g.transform(lambda s: s.rolling(3, min_periods=1).sum())
    r24 = g.transform(lambda s: s.rolling(24, min_periods=1).sum())
    vuln = (0.45 * df["hist_flood_freq"] + 0.30 * df["impervious_pct"] / 100
            + 0.15 * np.clip(1 - df["drain_dist_km"] / 2.5, 0, 1)
            + 0.10 * np.clip((905 - df["elevation_m"]) / 30, 0, 1))
    latent = (r3 / 25 + r24 / 90) * (0.6 + 1.2 * vuln) + rng.normal(0, 0.12, len(df))
    df["_ev"] = (latent > 1.15).astype(float)
    # max over t+1..t+3: reverse, rolling max over 3, reverse back, shift
    fut = df.groupby("zone_id")["_ev"].transform(lambda s: s[::-1].rolling(3, min_periods=3).max()[::-1].shift(-1))
    df["flood_next_3h"] = fut
    return df.drop(columns="_ev")
