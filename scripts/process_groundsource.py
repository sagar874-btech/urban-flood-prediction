"""Retrospective Groundsource report-polygon crosswalk, not flood labels."""
import argparse, hashlib, json, shutil
from pathlib import Path
from collections import defaultdict
import numpy as np
import pandas as pd
import shapely as sh
from shapely.geometry import shape, mapping, Point
from shapely.ops import transform
from shapely.strtree import STRtree
from pyproj import Transformer
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.patches import Polygon as Patch

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--input',required=True,type=Path); a=p.parse_args()
    out=ROOT/'data/historical_evidence/groundsource'; out.mkdir(parents=True,exist_ok=True)
    raw=out/'bengaluru_flood_events_original.csv'
    if a.input.resolve()!=raw.resolve(): shutil.copyfile(a.input,raw)
    wardfile=ROOT/'data/geojson/gba_wards_2025_analysis.geojson'
    ward=json.loads(wardfile.read_text())['features']; wgeom=[shape(f['geometry']) for f in ward]; props=[f['properties'] for f in ward]
    proj=Transformer.from_crs(4326,32643,always_xy=True).transform
    wg=[transform(proj,g) for g in wgeom]; tree=STRtree(wg)
    d=pd.read_csv(raw,dtype={'uuid':str}); assert d.uuid.is_unique and not d.isna().any().any()
    start=pd.to_datetime(d.start_date,format='%Y-%m-%d',errors='raise'); end=pd.to_datetime(d.end_date,format='%Y-%m-%d',errors='raise'); assert (start<=end).all()
    geom=sh.from_wkt(d.geometry.to_numpy()); assert all(sh.is_valid(geom)) and not any(sh.is_empty(geom)) and all(np.isin(sh.get_type_id(geom),[3,6])); assert (d.area_km2>0).all()
    records=[]; matches=[]; ward_ids=defaultdict(set); ward_dates=defaultdict(set); ward_starts=defaultdict(set); city_dates=set(); city_starts=set(); year_counts=defaultdict(int)
    # Vectorised overlay: query report tree using ward polygons, avoiding repeated per-report topology setup.
    pg=sh.transform(geom,proj,interleaved=False); wa=np.asarray(wg,dtype=object)
    pairs=STRtree(pg).query(wa,predicate='intersects')
    areas=sh.area(sh.intersection(wa[pairs[0]],pg[pairs[1]])); keep=areas>0.01; tiny=int((~keep).sum())
    wi,ri=pairs[:,keep]; areas=areas[keep]; by_report=defaultdict(list)
    for j,i,area in zip(wi,ri,areas): by_report[int(i)].append((int(j),float(area)))
    for i,hit in sorted(by_report.items()):
        row=d.iloc[i]; sd=row.start_date; ed=row.end_date
        dates=set(pd.date_range(sd,ed,freq='D').strftime('%Y-%m-%d'))
        city_dates.update(dates); city_starts.add(sd); year_counts[sd[:4]]+=1
        for j,area in hit:
            w=props[j]; ward_ids[j].add(row.uuid); ward_dates[j].update(dates); ward_starts[j].add(sd)
            matches.append({'uuid':row.uuid,'start_date':sd,'end_date':ed,'ward_feature_id':w['id'],'corporation':w['corporation'],'ward_id':w['ward_id'],'ward_name':w['ward_name'],'intersection_km2':area/1e6,'fraction_of_ward':area/wg[j].area})
        records.append({'uuid':row.uuid,'start_date':sd,'end_date':ed,'source_area_km2':row.area_km2,'sum_ward_intersection_km2':sum(area for _,area in hit)/1e6,'ward_matches':len(hit),'geometry':row.geometry})
    m=pd.DataFrame(matches); c=pd.DataFrame(records); m.to_csv(out/'report_ward_intersections.csv',index=False); c.to_csv(out/'city_intersecting_reports.csv',index=False)
    summaries=[]; display=[]
    for j,w in enumerate(props):
        r={k:w[k] for k in ('id','corporation','ward_id','ward_name')}; r.update(report_polygons=len(ward_ids[j]),distinct_start_dates=len(ward_starts[j]),distinct_report_interval_dates=len(ward_dates[j])); summaries.append(r)
        g=wgeom[j].simplify(.00008,preserve_topology=True); display.append({'type':'Feature','geometry':mapping(g),'properties':r})
    s=pd.DataFrame(summaries); s['ward_id']=s.ward_id.astype(str); s.to_csv(out/'ward_report_summary.csv',index=False)
    public=ROOT/'frontend/public/gis'; (public/'groundsource_ward_reports.geojson').write_text(json.dumps({'type':'FeatureCollection','features':display},separators=(',',':')))
    z=pd.read_csv(ROOT/'data/geojson/sample_centroid_ward_matches.csv',dtype={'ward_id':str}); z=z.merge(s,on=['corporation','ward_id','ward_name'],validate='many_to_one'); z.to_csv(out/'monitoring_centroid_ward_reports.csv',index=False)
    wx=pd.read_csv(ROOT/'data/historical_evidence/bengaluru_hourly_weather_2016_2025.csv'); wx['local_date']=pd.to_datetime(wx.timestamp_utc,utc=True).dt.tz_convert('Asia/Kolkata').dt.strftime('%Y-%m-%d')
    daily=wx.groupby('local_date').agg(hourly_records=('precipitation_mm','size'),precipitation_mm=('precipitation_mm','sum'),max_hourly_precipitation_mm=('precipitation_mm','max')).reset_index(); daily=daily[daily.hourly_records==24]
    day=pd.DataFrame({'reported_interval_date':sorted(city_dates)}); day['is_report_start_date']=day.reported_interval_date.isin(city_starts); day=day.merge(daily,left_on='reported_interval_date',right_on='local_date',how='left'); day.drop(columns='local_date').to_csv(out/'reported_dates_weather_comparison.csv',index=False)
    yearly=pd.DataFrame([{'start_year':y,'report_polygons':n} for y,n in sorted(year_counts.items())]); yearly.to_csv(out/'city_reports_by_start_year.csv',index=False)
    audit={'source_url':'https://zenodo.org/records/18647054','uploaded_csv_sha256':hashlib.sha256(raw.read_bytes()).hexdigest(),'ward_analysis_sha256':hashlib.sha256(wardfile.read_bytes()).hexdigest(),'candidate_records':len(d),'valid_geometries':int(sh.is_valid(geom).sum()),'missing_values':int(d.isna().sum().sum()),'unique_ids':int(d.uuid.nunique()),'earliest_candidate_start':str(d.start_date.min()),'latest_candidate_end':str(d.end_date.max()),'city_intersecting_records':len(c),'excluded_no_positive_ward_overlap':len(d)-len(c),'ward_intersection_rows':len(m),'wards_with_reports':int((s.report_polygons>0).sum()),'city_distinct_start_dates':len(city_starts),'city_distinct_report_interval_dates':len(city_dates),'city_earliest_start':str(c.start_date.min()),'city_latest_end':str(c.end_date.max()),'report_interval_dates_with_complete_weather':int(day.hourly_records.notna().sum()),'start_dates_with_complete_weather':int((day.is_report_start_date & day.hourly_records.notna()).sum()),'tiny_or_touch_only_intersections_skipped':tiny,'max_report_duration_calendar_days_inclusive':int((end-start).dt.days.max()+1),'method':'Positive intersection > 0.01 m², UTM 43N; retrospective Dec 2025 ward reference. Date comparisons use inclusive source dates and IST weather calendar dates, no claim of source timezone. No negative labels or precise onset/cessation. Counts represent source report polygons, not distinct physical floods. Single weather grid point only.'}
    (out/'groundsource_audit.json').write_text(json.dumps(audit,indent=2)); print(json.dumps(audit,indent=2)); print(z[['sample_zone','ward_name','report_polygons','distinct_start_dates']].to_string(index=False)); print(yearly.to_string(index=False))
    fig,ax=plt.subplots(figsize=(9,9)); patches=[]; values=[]
    for j,g in enumerate(wg):
        for poly in ([g] if g.geom_type=='Polygon' else g.geoms):
            patches.append(Patch(np.asarray(poly.exterior.coords),closed=True)); values.append(len(ward_ids[j]))
    pc=PatchCollection(patches,cmap='YlOrRd',edgecolor='#777777',linewidth=.25); pc.set_array(np.array(values)); ax.add_collection(pc); ax.autoscale_view(); ax.set_aspect('equal'); ax.set_xlabel('UTM 43N easting (m)'); ax.set_ylabel('UTM 43N northing (m)'); ax.ticklabel_format(style='plain',useOffset=False); ax.set_title('Groundsource historical report polygons by GBA ward\nRetrospective December 2025 boundaries | not a flood-risk map',fontsize=13); fig.colorbar(pc,ax=ax,shrink=.7,label='Distinct source report IDs intersecting ward'); fig.text(.5,.025,'Source: supplied Groundsource CSV (Zenodo 18647054) and supplied GBA ward data.\nCounts may include multiple polygons from one event; zero is not proof of no flooding.',ha='center',fontsize=8); fig.savefig(out/'groundsource_ward_report_map.png',dpi=200,bbox_inches='tight'); plt.close(fig)

if __name__=='__main__': main()
