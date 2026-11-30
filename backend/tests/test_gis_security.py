import logging, pytest
from app.services import gis_service as g

def test_haversine_known_distance():
    assert 1.1 < g.haversine_km(12.9, 77.6, 12.91, 77.6) < 1.12   # 0.01 deg lat ~ 1.11 km

def test_square_polygon_contains_centroid_not_far_point():
    poly = g.square_polygon(12.93, 77.68, 1.5)
    assert g.point_in_geometry(12.93, 77.68, poly) and not g.point_in_geometry(13.2, 77.9, poly)

def test_nearest_returns_none_beyond_limit():
    class L:  # minimal stand-in
        def __init__(s, lat, lon): s.lat, s.lon = lat, lon
    assert g.nearest(12.93, 77.68, [L(13.5, 78.5)], 5.0) is None
    assert g.nearest(12.93, 77.68, [L(12.931, 77.681)], 5.0) is not None

def test_log_redaction():
    from app.core.logging import RedactFilter
    r = logging.LogRecord("x", logging.INFO, "", 0, "login password=hunter2 api_key: abc123", (), None)
    RedactFilter().filter(r)
    assert "hunter2" not in r.msg and "abc123" not in r.msg and "[REDACTED]" in r.msg

def test_password_hash_roundtrip():
    pytest.importorskip("jwt"); pytest.importorskip("pydantic_settings")
    from app.core.security import hash_password, verify_password
    h = hash_password("correct horse battery"); assert verify_password("correct horse battery", h) and not verify_password("nope", h)
