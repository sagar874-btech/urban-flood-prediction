"""Spatial helpers. Shapely used when installed; haversine otherwise."""
from __future__ import annotations
import math
from typing import Optional

def haversine_km(lat1, lon1, lat2, lon2) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))

def square_polygon(lat: float, lon: float, half_km: float = 1.5) -> dict:
    """Illustrative square polygon around a centroid (GeoJSON, lon/lat order). Not an official boundary."""
    dlat = half_km / 110.574
    dlon = half_km / (111.320 * math.cos(math.radians(lat)))
    ring = [[lon - dlon, lat - dlat], [lon + dlon, lat - dlat], [lon + dlon, lat + dlat], [lon - dlon, lat + dlat], [lon - dlon, lat - dlat]]
    return {"type": "Polygon", "coordinates": [ring]}

def point_in_geometry(lat: float, lon: float, geom: dict) -> bool:
    try:
        from shapely.geometry import Point, shape
        return shape(geom).contains(Point(lon, lat))
    except ImportError:
        ring = geom["coordinates"][0]; inside = False
        for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
            if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
                inside = not inside
        return inside

def nearest(lat: float, lon: float, locations: list, max_km: float = 5.0) -> Optional[object]:
    """Nearest location with static attributes; None if none within max_km (no silent extrapolation)."""
    best, bd = None, 1e9
    for loc in locations:
        d = haversine_km(lat, lon, loc.lat, loc.lon)
        if d < bd: best, bd = loc, d
    return best if best is not None and bd <= max_km else None

def feature_collection(features: list[dict]) -> dict:
    return {"type": "FeatureCollection", "features": features}
