"""Synthetic fixtures exercise structural checks; not actual GIS/flood evidence."""
import json
from pathlib import Path
from shapely.geometry import box, mapping, shape
from scripts.validate_real_inputs import validate, SAMPLE
from scripts.build_training_data import reviewed_zones


def test_bundled_sample_rejected():
    report=validate(SAMPLE)
    assert report['status']=='BLOCKED'
    assert report['checks']['valid_geometry_count']==12
    assert report['checks']['overlapping_zone_pairs']==5
    assert report['checks']['accepted_event_rows']==0


def test_reviewed_geometry_and_attributes_preserved(tmp_path):
    original=json.loads(SAMPLE.read_text())
    features=[]
    for i,f in enumerate(original['features']):
        x=77.1+i*.02
        g=box(x,12.9,x+.01,12.91)
        p=dict(f['properties'],is_sample=False,polygon_is_approximate=False,source_url='https://example.invalid/test-fixture',attributes_source='synthetic test fixture',elevation_m=910+i,slope_deg=2,drain_dist_km=.5,impervious_pct=30,hist_flood_freq=0)
        features.append({'type':'Feature','geometry':mapping(g),'properties':p})
    zones=tmp_path/'zones.json'; zones.write_text(json.dumps({'type':'FeatureCollection','features':features}))
    ref=tmp_path/'ref.json'; ref.write_text(json.dumps({'type':'FeatureCollection','features':[{'type':'Feature','geometry':mapping(box(77,12.8,78,13.1)),'properties':{}}]}))
    events=tmp_path/'events.csv'; events.write_text('date,area,start_hour,end_hour,severity,source_url,verified\n2023-01-01,Bellandur,8,10,unknown,https://example.invalid/test-fixture,true\n')
    coverage=tmp_path/'coverage.csv'; coverage.write_text('area,start_ist,end_ist,source_url,verified\nBellandur,2023-01-01T00:00:00,2023-01-02T00:00:00,https://example.invalid/test-fixture,true\n')
    report=validate(zones,ref,events,coverage)
    assert report['status']=='STRUCTURAL_CHECKS_PASS_SOURCE_REVIEW_REQUIRED'
    assert report['checks']['covered_event_rows']==1
    rows, source=reviewed_zones(zones)
    for r in rows:
        f=source[r['zone_name'].lower()]; point=shape(f['geometry']).representative_point()
        assert r['lat']==point.y and r['lon']==point.x
        assert r['elevation_m']==f['properties']['elevation_m']
    # Missing explicit provenance flags must fail, even with valid geometry.
    features[0]['properties'].pop('is_sample')
    zones.write_text(json.dumps({'type':'FeatureCollection','features':features}))
    assert validate(zones,ref,events,coverage)['status']=='BLOCKED'
