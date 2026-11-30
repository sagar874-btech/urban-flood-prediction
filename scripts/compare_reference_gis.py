"""Compare supplied reference DEM/KML against project GIS; not survey validation.
Run from project root: python scripts/compare_reference_gis.py --south ... --north ... --kml ...
Requires numpy, pandas, shapely, pyproj, rasterio, geopandas, matplotlib.
"""
import argparse, hashlib, json, shutil
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio as rio
from rasterio.merge import merge
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.features import geometry_mask
from shapely import make_valid, union_all
from shapely.geometry import Polygon, Point
from shapely.ops import transform
from pyproj import Transformer
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
NS={'k':'http://www.opengis.net/kml/2.2'}

def polygons(g):
    if g.geom_type=='Polygon': return [g]
    if hasattr(g,'geoms'): return [p for c in g.geoms for p in polygons(c)]
    return []

def ring(el):
    return [tuple(map(float,v.split(',')[:2])) for v in el.text.split()]

def read_kml(path):
    result={}; invalid=0
    for pm in ET.parse(path).findall('.//k:Placemark',NS):
        props={e.attrib['name']:e.text for e in pm.findall('.//k:SimpleData',NS)}
        ps=[]
        for p in pm.findall('.//k:Polygon',NS):
            outer=ring(p.find('k:outerBoundaryIs/k:LinearRing/k:coordinates',NS))
            holes=[ring(c) for c in p.findall('k:innerBoundaryIs/k:LinearRing/k:coordinates',NS)]
            ps.append(Polygon(outer,holes))
        if not ps: raise ValueError('Missing polygon')
        invalid+=int(any(not p.is_valid for p in ps))
        g=union_all([q for p in ps for q in polygons(make_valid(p))]); key=(props['Corporation'],str(int(props['ward_id'])))
        if key in result or g.is_empty or not g.is_valid: raise ValueError(f'Bad or duplicate {key}')
        result[key]=(props,g)
    return result,invalid

def stats(a):
    a=np.asarray(a,dtype='float64'); a=a[np.isfinite(a)]
    return dict(n=int(len(a)),mean_difference_m=float(a.mean()),mae_m=float(np.abs(a).mean()),rmse_m=float(np.sqrt(np.mean(a*a))),median_difference_m=float(np.median(a)),p95_absolute_difference_m=float(np.quantile(np.abs(a),.95))) if len(a) else dict(n=0)

def main():
    ap=argparse.ArgumentParser(); [ap.add_argument('--'+v,type=Path,required=True) for v in ('south','north','kml')]; args=ap.parse_args()
    out=ROOT/'data/reference_validation'; out.mkdir(exist_ok=True)
    wards=gpd.read_file(ROOT/'data/geojson/gba_wards_2025_analysis.geojson'); wp=wards.to_crs(32643)
    ref,invalid=read_kml(args.kml); projector=Transformer.from_crs(4326,32643,always_xy=True).transform
    rows=[]
    for r in wp.itertuples():
        k=(r.corporation,str(int(r.ward_id)))
        if k not in ref: continue
        p,g=ref[k]; g=transform(projector,g); a=r.geometry
        i=a.intersection(g).area; u=a.area+g.area-i
        rows.append(dict(corporation=k[0],ward_id=k[1],project_name=r.ward_name,reference_name=p['ward_name'],names_match=r.ward_name.strip().casefold()==p['ward_name'].strip().casefold(),project_area_km2=a.area/1e6,reference_area_km2=g.area/1e6,intersection_over_union=i/u,symmetric_difference_m2=max(0,u-i)))
    df=pd.DataFrame(rows); df.to_csv(out/'ward_boundary_comparison.csv',index=False)
    keyset={(r.corporation,str(int(r.ward_id))) for r in wp.itertuples()}
    centroid_rows=[]
    for r in pd.read_csv(ROOT/'data/geojson/sample_centroid_ward_matches.csv').itertuples():
        matches=[(k,v[0]['ward_name']) for k,v in ref.items() if v[1].covers(Point(r.longitude,r.latitude))]
        centroid_rows.append(dict(sample_zone=r.sample_zone,existing_corporation=r.corporation,existing_ward_id=r.ward_id,existing_ward_name=r.ward_name,reference_match_count=len(matches),reference_corporation=';'.join(k[0] for k,n in matches),reference_ward_id=';'.join(k[1] for k,n in matches),reference_ward_name=';'.join(n for k,n in matches)))
    pd.DataFrame(centroid_rows).to_csv(out/'monitoring_reference_ward_matches.csv',index=False)
    # Investigate non-overlap by searching for the best geometrical match, not renumbering.
    cross_rows=[]
    for row in df[df.intersection_over_union<.99].itertuples():
        a=wp[(wp.corporation==row.corporation)&(wp.ward_id.astype(str)==str(row.ward_id))].geometry.iloc[0]
        candidates=[]
        for k,(p,g) in ref.items():
            if k[0]!=row.corporation: continue
            g=transform(projector,g)
            if not a.intersects(g): continue
            intersection=a.intersection(g).area
            candidates.append((min(1.0,intersection/(a.area+g.area-intersection)),k,p['ward_name']))
        if candidates:
            score,k,name=max(candidates,key=lambda v:v[0]);cross_rows.append(dict(corporation=row.corporation,project_ward_id=row.ward_id,project_ward_name=row.project_name,best_reference_ward_id=k[1],best_reference_name=name,best_iou=score))
    pd.DataFrame(cross_rows).to_csv(out/'ward_geometry_best_matches.csv',index=False)
    with rio.open(ROOT/'data/terrain/elevation_m.tif') as base:
        elev=base.read(1).astype('float32'); profile=base.profile; tr=base.transform; crs=base.crs; shape=elev.shape
        srcs=[rio.open(args.south),rio.open(args.north)]
        try:
            assert all(s.crs.to_epsg()==4326 and s.count==1 for s in srcs)
            bounds=transform_bounds(crs,'EPSG:4326',*base.bounds); bounds=(bounds[0]-.002,bounds[1]-.002,bounds[2]+.002,bounds[3]+.002)
            mosaic,mt=merge(srcs,bounds=bounds,dtype='float32',nodata=-9999)
            aligned=np.full(shape,-9999,dtype='float32')
            reproject(mosaic[0],aligned,src_transform=mt,src_crs='EPSG:4326',src_nodata=-9999,dst_transform=tr,dst_crs=crs,dst_nodata=-9999,resampling=Resampling.bilinear)
        finally:
            for s in srcs:s.close()
        inside=geometry_mask(list(wp.geometry),out_shape=shape,transform=tr,invert=True)
        valid=inside & np.isfinite(elev) & np.isfinite(aligned) & (elev!=base.nodata)&(aligned!=-9999)
        diff=np.where(valid,aligned-elev,np.nan)
        metrics=stats(diff[valid]); metrics.update(ward_pixels=int(inside.sum()),coverage_pct=float(100*valid.sum()/inside.sum()),correlation=float(np.corrcoef(elev[valid],aligned[valid])[0,1]))
        profile.update(dtype='float32',count=1,nodata=-9999,compress='deflate',predictor=3)
        for filename,arr in [('copernicus_elevation_aligned.tif',aligned),('elevation_difference_wards.tif',np.where(valid,diff,-9999))]:
            with rio.open(out/filename,'w',**profile) as d:d.write(arr,1)
        # Ward stats use the same pixel-center inclusion as the city mask.
        ward_rows=[]
        for r in wp.itertuples():
            mask=geometry_mask([r.geometry],out_shape=shape,transform=tr,invert=True); v=mask&valid
            ward_rows.append(dict(corporation=r.corporation,ward_id=r.ward_id,ward_name=r.ward_name,coverage_pct=100*v.sum()/mask.sum(),**stats(diff[v])))
        pd.DataFrame(ward_rows).to_csv(out/'ward_elevation_comparison.csv',index=False)
        pts=pd.read_csv(ROOT/'data/terrain/monitoring_centroid_terrain.csv'); xy=[projector(x,y) for x,y in zip(pts.longitude,pts.latitude)]; indices=[base.index(x,y) for x,y in xy]
        pts['project_aligned_pixel_m']=[float(elev[r,c]) for r,c in indices]; pts['copernicus_aligned_pixel_m']=[float(aligned[r,c]) for r,c in indices];pts['difference_m']=pts.copernicus_aligned_pixel_m-pts.project_aligned_pixel_m;pts.to_csv(out/'monitoring_elevation_comparison.csv',index=False)
        fig,ax=plt.subplots(figsize=(8,8)); lim=max(1,np.nanquantile(np.abs(diff),.98)); im=ax.imshow(diff,cmap='RdBu_r',vmin=-lim,vmax=lim,extent=(base.bounds.left,base.bounds.right,base.bounds.bottom,base.bounds.top));wp.boundary.plot(ax=ax,color='#333333',linewidth=.18);ax.set_title('Bengaluru | Copernicus minus existing DEM');ax.set_xlabel('UTM 43N easting (m)');ax.set_ylabel('UTM 43N northing (m)');fig.colorbar(im,ax=ax,label='Elevation difference (m)',shrink=.72,extend='both');fig.text(.5,.025,'30 m common grid; unadjusted vertical references. Product agreement, not ground truth.',ha='center',fontsize=8);fig.savefig(out/'elevation_difference_map.png',dpi=180,bbox_inches='tight');plt.close(fig)
    audit={'inputs':[{'file':p.name,'sha256':hashlib.file_digest(p.open('rb'),'sha256').hexdigest()} for p in (args.south,args.north,args.kml)],'boundaries':{'project_wards':len(wards),'reference_wards':len(ref),'matched':len(df),'reference_placemarks_with_invalid_polygon':invalid,'missing_project_keys':sorted(keyset-set(ref)),'extra_reference_keys':sorted(set(ref)-keyset),'names_match':int(df.names_match.sum()),'iou_min':float(df.intersection_over_union.min()),'iou_median':float(df.intersection_over_union.median()),'iou_ge_0_99':int((df.intersection_over_union>=.99).sum()),'symmetric_difference_total_m2':float(df.symmetric_difference_m2.sum())},'elevation':metrics,'limits':['Comparison is not surveyed truth; source lineage may overlap.','No vertical datum adjustment: existing HGT underlying DEM and vertical datum not independently verified.','Both products can include surface features; differences include interpolation, reference datum and acquisition dates.','Ward KML and NOTF GeoJSON may share source; boundary agreement does not prove independent accuracy.','No change to training data, active model or flood labels.']}
    (out/'reference_audit.json').write_text(json.dumps(audit,indent=2)); print(json.dumps(audit,indent=2))
    shutil.copy2(args.kml,out/'reference_wards.kml')

if __name__=='__main__':main()
