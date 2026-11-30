"""Live smoke test against a RUNNING API (default http://127.0.0.1:8000). Exits 3 (SKIPPED) if unreachable.
Usage: python tests/test_smoke_live.py [base_url]"""
import json, sys, urllib.request, urllib.error

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
def get(path):
    with urllib.request.urlopen(f"{BASE}/api/v1{path}", timeout=15) as r: return r.status, json.load(r)

try: get("/health")
except Exception as e: print(f"SKIPPED: API not reachable at {BASE} ({type(e).__name__})"); sys.exit(3)  # 3 = skipped (distinct from pass)

checks = {
    "health": lambda: get("/health")[1]["database"] is True,
    "flood-zones (sample-flagged)": lambda: all(f["properties"]["is_sample"] for f in get("/flood-zones")[1]["features"]),
    "alerts list": lambda: "items" in get("/alerts")[1],
    "incidents hide reporter": lambda: all("reporter_id" not in i for i in get("/incidents")[1]["items"]),
    "model performance report": lambda: "metrics_test" in get("/analytics/model-performance")[1],
    "data-sources status": lambda: len(get("/data-sources/status")[1]) >= 1,
    "weather (needs internet)": lambda: get("/weather/current?lat=12.97&lon=77.59")[1]["provider"] == "open-meteo",
}
failed = 0
for name, fn in checks.items():
    try: ok = bool(fn())
    except urllib.error.HTTPError as e: ok = False; name += f" [HTTP {e.code}]"
    except Exception as e: ok = False; name += f" [{type(e).__name__}]"
    print(("PASS " if ok else "FAIL ") + name); failed += (not ok)
sys.exit(1 if failed else 0)
