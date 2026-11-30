"""Open-Meteo integration. Endpoints/params follow the public Open-Meteo docs (api.open-meteo.com/v1/forecast,
archive-api.open-meteo.com/v1/archive) - NOT VERIFIED against the live service from the build sandbox (no network).

Data semantics: past-hours values returned by the forecast endpoint are model analysis, NOT station observations.
Open-Meteo data is CC BY 4.0; the free tier is for non-commercial use - attribute and respect rate limits."""
from __future__ import annotations
import logging, time
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
import httpx
from ..core.config import get_settings

log = logging.getLogger(__name__)
_cache: dict[tuple, tuple[float, dict]] = {}
_rate_limited_until = 0.0

class WeatherUnavailable(RuntimeError):
    pass

def _check_coords(lat: float, lon: float):
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid coordinates")

def _get(url: str, params: dict, ttl: int | None = None, retries: int = 2) -> dict:
    global _rate_limited_until
    s = get_settings()
    ttl = s.weather_cache_seconds if ttl is None else ttl
    key = (url, tuple(sorted(params.items())))
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < ttl:
        return {**hit[1], "_cached": True}
    if s.open_meteo_api_key:
        params = {**params, "apikey": s.open_meteo_api_key}
    last = None
    for attempt in range(retries + 1):
        if time.monotonic() < _rate_limited_until:
            raise WeatherUnavailable("Open-Meteo cooldown active after HTTP 429")
        try:
            r = httpx.get(url, params=params, timeout=s.http_timeout_seconds)
            if r.status_code == 429:
                delay = 1800.0
                retry_after = r.headers.get("Retry-After")
                if retry_after:
                    try:
                        delay = max(delay, float(retry_after))
                    except ValueError:
                        try:
                            dt = parsedate_to_datetime(retry_after)
                            delay = max(delay, dt.timestamp() - time.time())
                        except (ValueError, TypeError, OverflowError):
                            pass
                _rate_limited_until = max(
                    _rate_limited_until,
                    time.monotonic() + delay
                )
                log.warning("Open-Meteo cooldown activated")
                raise WeatherUnavailable("Open-Meteo rate limit reached (HTTP 429)")
            r.raise_for_status()
            data = r.json()
            _cache[key] = (time.time(), data)
            return {**data, "_cached": False}
        except WeatherUnavailable:
            raise
        except Exception as e:  # network, timeout, 5xx
            last = e
            log.warning("weather fetch failed (attempt %s): %s", attempt + 1, type(e).__name__)
            time.sleep(0.5 * 2 ** attempt)
    if hit:  # serve stale cache explicitly marked
        return {**hit[1], "_cached": True, "_stale": True}
    raise WeatherUnavailable(f"Weather provider unreachable: {type(last).__name__}")

def fetch_bundle(lat: float, lon: float, past_days: int = 2, forecast_days: int = 3) -> dict:
    """Current + hourly (past & future) in one call."""
    _check_coords(lat, lon)
    p = {"latitude": round(lat, 4), "longitude": round(lon, 4), "timezone": "UTC",
         "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
         "hourly": "precipitation,relative_humidity_2m,temperature_2m,precipitation_probability",
         "past_days": past_days, "forecast_days": forecast_days}
    return _get(f"{get_settings().open_meteo_base_url}/forecast", p)

def current(lat: float, lon: float) -> dict:
    d = fetch_bundle(lat, lon)
    c = d.get("current") or {}
    return {"lat": lat, "lon": lon, "time": c.get("time"), "temperature_c": c.get("temperature_2m"),
            "humidity_pct": c.get("relative_humidity_2m"), "precipitation_mm": c.get("precipitation"),
            "wind_kmh": c.get("wind_speed_10m"), "provider": "open-meteo", "data_kind": "model_analysis",
            "cached": d.get("_cached", False), "stale": d.get("_stale", False),
            "attribution": "Weather data by Open-Meteo.com (CC BY 4.0)"}

def hourly_frame(lat: float, lon: float):
    """Hourly pandas frame with an `is_forecast` flag (valid_time > now)."""
    import pandas as pd
    d = fetch_bundle(lat, lon)
    h = d["hourly"]
    df = pd.DataFrame({"time": pd.to_datetime(h["time"], utc=True), "precip_mm": h["precipitation"],
                       "humidity": h["relative_humidity_2m"], "temp_c": h["temperature_2m"],
                       "precip_prob": h.get("precipitation_probability")})
    df["is_forecast"] = df["time"] > pd.Timestamp(datetime.now(timezone.utc)).floor("h")
    return df, d

def forecast(lat: float, lon: float) -> dict:
    df, d = hourly_frame(lat, lon)
    fut = df[df["is_forecast"]]
    daily = fut.assign(day=fut["time"].dt.strftime("%Y-%m-%d")).groupby("day")["precip_mm"].sum().round(2)
    return {"lat": lat, "lon": lon, "provider": "open-meteo", "data_kind": "forecast",
            "hourly": [{"time": t.isoformat(), "precipitation_mm": p, "precipitation_probability": pp}
                       for t, p, pp in zip(fut["time"], fut["precip_mm"], fut["precip_prob"])],
            "daily_precipitation_mm": daily.to_dict(),
            "next_24h_mm": round(float(fut["precip_mm"].head(24).sum()), 2),
            "cached": d.get("_cached", False), "attribution": "Weather data by Open-Meteo.com (CC BY 4.0)"}

def history(lat: float, lon: float, start: str, end: str) -> dict:
    """Daily precipitation from the Open-Meteo archive (ERA5-family reanalysis; not gauge data)."""
    _check_coords(lat, lon)
    p = {"latitude": round(lat, 4), "longitude": round(lon, 4), "start_date": start, "end_date": end,
         "daily": "precipitation_sum", "timezone": "UTC"}
    d = _get(f"{get_settings().open_meteo_archive_url}/archive", p, ttl=3600)
    dl = d.get("daily", {})
    return {"data_kind": "reanalysis", "provider": "open-meteo-archive",
            "series": [{"date": t, "precipitation_mm": v} for t, v in zip(dl.get("time", []), dl.get("precipitation_sum", []))]}
