"""Quick check of the Open-Meteo integration.  Usage: python scripts/fetch_weather.py [lat lon]
Prints current weather + next-24h forecast, or a clear message if the provider is unreachable."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.services import weather_service as w

lat, lon = (float(sys.argv[1]), float(sys.argv[2])) if len(sys.argv) == 3 else (12.9716, 77.5946)
try:
    cur, fc = w.current(lat, lon), w.forecast(lat, lon)
except w.WeatherUnavailable as e:
    sys.exit(f"UNAVAILABLE: {e}\nCheck your internet connection / Open-Meteo rate limits (HTTP 429).")
print(f"Current @ {lat},{lon}: {cur['temperature_c']} C, {cur['humidity_pct']}% RH, {cur['precipitation_mm']} mm  ({cur['data_kind']}, as of {cur['time']})")
print(f"Forecast next 24 h: {fc['next_24h_mm']} mm;  daily: {fc['daily_precipitation_mm']}")
print(cur["attribution"])
