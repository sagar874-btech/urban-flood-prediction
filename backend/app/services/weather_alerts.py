"""Rainfall threshold inputs independent of the ML model."""
from datetime import datetime, timezone
import pandas as pd
import numpy as np
from . import weather_service
from ..ml.features import add_rainfall_features

def rainfall_inputs(lat, lon):
    frame, meta = weather_service.hourly_frame(lat, lon)
    if meta.get('_stale'):
        raise weather_service.WeatherUnavailable('Weather cache is stale')
    now = pd.Timestamp(datetime.now(timezone.utc))
    frame = frame.loc[frame.time <= now.floor('h'), ['time', 'precip_mm']].copy()
    if frame.empty or now - frame.time.max() > pd.Timedelta(hours=3):
        raise weather_service.WeatherUnavailable('Recent hourly weather unavailable')
    frame['precip_mm'] = pd.to_numeric(frame.precip_mm, errors='coerce')
    frame.loc[~np.isfinite(frame.precip_mm) | (frame.precip_mm < 0), 'precip_mm'] = np.nan
    frame['zone_id'] = 0
    try:
        row = add_rainfall_features(frame).iloc[-1]
    except ValueError as exc:
        raise weather_service.WeatherUnavailable(str(exc)) from exc
    result = {k: float(row[k]) if pd.notna(row[k]) else None for k in ('rain_1h','rain_3h','rain_24h')}
    if all(v is None for v in result.values()):
        raise weather_service.WeatherUnavailable('No complete rainfall window')
    return result, row.time.isoformat()
