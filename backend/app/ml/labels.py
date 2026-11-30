"""Label construction for REAL training data. Pure pandas (no network) so it is unit-testable.

Time convention: all model/weather timestamps are naive UTC. Event files are written in India Standard Time
(IST, UTC+5:30) because that is how events are reported; they are converted here.

Label semantics: y(t) = 1 when the target happens inside (t, t+horizon]. Features use only data up to t."""
from __future__ import annotations
import numpy as np
import pandas as pd

IST = "Asia/Kolkata"

def _to_utc(ts: pd.Timestamp) -> pd.Timestamp:
    return ts.tz_localize(IST).tz_convert("UTC").tz_localize(None)

def load_events(path) -> pd.DataFrame:
    """CSV columns: date (YYYY-MM-DD), area (zone name); optional start_hour, end_hour (0-24, IST), severity,
    source_url, verified. Rows without hours are treated as 'sometime that day' (timing approximated)."""
    ev = pd.read_csv(path)
    ev.columns = [c.strip().lower() for c in ev.columns]
    miss = {"date", "area"} - set(ev.columns)
    if miss: raise ValueError(f"events file missing columns: {sorted(miss)}")
    ev["date"] = pd.to_datetime(ev["date"], errors="raise")
    for c in ("start_hour", "end_hour"):
        ev[c] = pd.to_numeric(ev[c], errors="coerce") if c in ev else np.nan
    bad = ev[(ev.start_hour < 0) | (ev.start_hour > 24) | (ev.end_hour < 0) | (ev.end_hour > 24)]
    if len(bad): raise ValueError(f"start_hour/end_hour must be within 0-24 (rows {list(bad.index)})")
    ev["area"] = ev["area"].astype(str).str.strip()
    return ev

def event_window(row) -> tuple[pd.Timestamp, pd.Timestamp, bool]:
    day = pd.Timestamp(row["date"]).normalize()
    if pd.notna(row["start_hour"]) and pd.notna(row["end_hour"]):
        s = _to_utc(day + pd.Timedelta(hours=float(row["start_hour"])))
        e = _to_utc(day + pd.Timedelta(hours=float(row["end_hour"])))
        if e <= s: e += pd.Timedelta(days=1)  # overnight event
        return s, e, False
    return _to_utc(day), _to_utc(day + pd.Timedelta(days=1)), True

def label_events(df: pd.DataFrame, events: pd.DataFrame, horizon: int = 3) -> tuple[pd.Series, dict]:
    """df: zone_name, time, precip_mm (hourly). Returns (0/1 label aligned to df.index, report)."""
    y = pd.Series(0, index=df.index, dtype=int)
    h = pd.Timedelta(hours=horizon)
    zones = {z.lower(): z for z in df["zone_name"].unique()}
    rep = {"events": len(events), "matched": 0, "unmatched_areas": [], "approximate_timing": 0, "outside_weather_range": 0}
    for _, r in events.iterrows():
        z = zones.get(r["area"].lower())
        if z is None:
            rep["unmatched_areas"].append(r["area"]); continue
        s, e, approx = event_window(r)
        sel = df["zone_name"] == z
        if approx:  # day-only report: centre the window on that day's rainfall peak in this zone
            day = df[sel & (df["time"] >= s) & (df["time"] < e)]
            if day.empty: rep["outside_weather_range"] += 1; continue
            r3 = day["precip_mm"].rolling(3, min_periods=1).sum()
            tp = day["time"].iloc[int(np.nanargmax(r3.values))]
            s, e = tp - pd.Timedelta(hours=2), tp + pd.Timedelta(hours=3)
            rep["approximate_timing"] += 1
        if not ((df["time"] >= s - h) & (df["time"] < e) & sel).any():
            rep["outside_weather_range"] += 1; continue
        y[sel & (df["time"] < e) & (df["time"] + h >= s)] = 1
        rep["matched"] += 1
    rep["unmatched_areas"] = sorted(set(rep["unmatched_areas"]))
    return y, rep

def label_rain_exceedance(df: pd.DataFrame, threshold_mm: float, horizon: int = 3) -> pd.Series:
    """1 if the rain total over t+1..t+horizon >= threshold. A heavy-rain NOWCAST label, NOT a flood label."""
    ordered = df.sort_values(["zone_name", "time"])
    segment = ordered.groupby("zone_name")["time"].diff().ne(pd.Timedelta(hours=1)).cumsum()
    g = ordered.groupby([ordered["zone_name"], segment])["precip_mm"]
    fut = g.transform(lambda s: s[::-1].rolling(horizon, min_periods=horizon).sum()[::-1].shift(-1))
    return (fut >= threshold_mm).astype(float).where(fut.notna()).reindex(df.index)

def hist_flood_freq(events: pd.DataFrame, zone_names: list[str], cutoff: pd.Timestamp, years: float) -> dict[str, float]:
    """Events/year per zone using ONLY events ending before `cutoff` (use start of modelling period) -
    min-max scaled to 0..1."""
    before = events.loc[[event_window(r)[1] <= cutoff for _, r in events.iterrows()]]
    raw = {z: float((before["area"].str.lower() == z.lower()).sum()) / max(years, 1e-9) for z in zone_names}
    m = max(raw.values()) if raw else 0
    return {z: (v / m if m > 0 else 0.0) for z, v in raw.items()}


def apply_observation_coverage(df, labels, coverage, horizon=3):
    """Keep labels only where a documented observation interval covers the full forecast window.

    Coverage columns: area, start_ist, end_ist, source_url, verified. Each interval
    must represent continuous flood monitoring, not just a rainfall record.
    Unknown hours remain NaN; never infer a dry hour from missing reports.
    """
    required = {"area", "start_ist", "end_ist", "source_url", "verified"}
    if not required.issubset(coverage.columns) or coverage.empty:
        raise ValueError("Documented observation coverage is required")
    known = pd.Series(False, index=df.index)
    zones = set(df.zone_name.str.lower())
    for r in coverage.itertuples(index=False):
        area = str(r.area).strip().lower()
        if area not in zones or str(r.verified).strip().lower() not in {"true", "1", "yes"} or not str(r.source_url).startswith(("https://", "http://")):
            raise ValueError("Invalid or unverified observation interval")
        s, e = _to_utc(pd.Timestamp(r.start_ist)), _to_utc(pd.Timestamp(r.end_ist))
        if pd.isna(s) or pd.isna(e) or e <= s:
            raise ValueError("Invalid observation interval times")
        known |= df.zone_name.str.lower().eq(area) & df.time.ge(s) & (df.time + pd.Timedelta(hours=horizon)).le(e)
    return labels.astype(float).where(known)
