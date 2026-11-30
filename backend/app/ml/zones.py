"""Illustrative Bengaluru monitoring zones.

IMPORTANT: coordinates are approximate area centroids and the terrain / drainage /
land-use attributes are ILLUSTRATIVE SAMPLE VALUES for local testing. They are not
survey data and not official flood-zone boundaries. Replace them through
scripts/import_geodata.py with values derived from a real DEM, drainage network and
land-use layer (see docs/dataset_sources.md).
"""
from __future__ import annotations

# id, name, lat, lon, elevation_m, slope_deg, drain_dist_km, impervious_pct, hist_flood_freq (0-1, illustrative)
ZONES = [
    (1, "Bellandur",    12.9304, 77.6784, 887, 0.8, 0.3, 78, 0.85),
    (2, "Varthur",      12.9395, 77.7410, 884, 0.9, 0.4, 62, 0.75),
    (3, "Silk Board",   12.9177, 77.6228, 892, 1.2, 0.6, 88, 0.70),
    (4, "Mahadevapura", 12.9913, 77.6970, 889, 1.0, 0.7, 82, 0.65),
    (5, "Koramangala",  12.9352, 77.6245, 900, 1.5, 0.5, 85, 0.55),
    (6, "HSR Layout",   12.9116, 77.6474, 896, 1.4, 0.8, 80, 0.45),
    (7, "Marathahalli", 12.9569, 77.7011, 893, 1.1, 0.9, 84, 0.50),
    (8, "Hebbal",       13.0358, 77.5970, 905, 2.0, 0.5, 74, 0.40),
    (9, "Yelahanka",    13.1007, 77.5963, 915, 2.2, 1.4, 55, 0.25),
    (10, "KR Puram",    13.0071, 77.6960, 885, 1.3, 0.6, 79, 0.45),
    (11, "Whitefield",  12.9698, 77.7500, 897, 1.6, 1.5, 58, 0.30),
    (12, "Jayanagar",   12.9250, 77.5938, 910, 2.4, 2.0, 83, 0.15),
]
ZONE_COLUMNS = ["zone_id", "zone_name", "lat", "lon", "elevation_m", "slope_deg",
                "drain_dist_km", "impervious_pct", "hist_flood_freq"]
STATIC_FEATURES = ["elevation_m", "slope_deg", "drain_dist_km", "impervious_pct", "hist_flood_freq"]
