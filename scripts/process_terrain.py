"""Derive terrain evidence from two supplied HGT tiles; no model activation."""
import argparse,gzip,tempfile,json,hashlib
from pathlib import Path
import numpy as np,pandas as pd,geopandas as gpd,rasterio as rio
from rasterio.merge import merge
from rasterio.warp import calculate_default_transform,reproject,Resampling
from rasterio.mask import mask
from rasterio.features import geometry_mask
from rasterio.transform import array_bounds
from shapely.geometry import mapping
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'data/terrain'; GIS=ROOT/'data/geojson'; PUBLIC=ROOT/'frontend/public/gis'; ND=-9999.
def main():
 p=argparse.ArgumentParser();p.add_argument('south',type=Path);p.add_argument('north',type=Path);args=p.parse_args();OUT.mkdir(parents=True,exist_ok=True)
 wards=gpd.read_file(GIS/'gba_wards_2025_analysis.geojson');assert wards.crs.to_epsg()==4326 and wards.is_valid.all()
 x0,y0,x1,y1=wards.total_bounds;bounds=(x0-.015,y0-.015,x1+.015,y1+.015);sources=[]
 with tempfile.TemporaryDirectory() as td:
  for path,name in [(args.south,'N12E077'),(args.north,'N13E077')]:
   raw=gzip.decompress(path.read_bytes());a=np.frombuffer(raw,dtype='>i2');assert a.size==3601**2 and not np.any(a==-32768)
   (Path(td)/(name+'.hgt')).write_bytes(raw);sources.append(dict(filename=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),samples=int(a.size),missing=int((a==-32768).sum()),min_m=int(a.min()),max_m=int(a.max())))
  with rio.open(Path(td)/'N12E077.hgt') as s,rio.open(Path(td)/'N13E077.hgt') as n:
   z,t=merge([s,n],bounds=bounds,nodata=-32768,dtype='int16')
 b=array_bounds(z.shape[1],z.shape[2],t);tr,w,h=calculate_default_transform('EPSG:4326','EPSG:32643',z.shape[2],z.shape[1],*b,resolution=30)
 dem=np.full((h,w),ND,dtype='float32');reproject(z[0],dem,src_transform=t,src_crs='EPSG:4326',src_nodata=-32768,dst_transform=tr,dst_crs='EPSG:32643',dst_nodata=ND,resampling=Resampling.bilinear)
 dy,dx=np.gradient(np.where(dem==ND,np.nan,dem),30,30);slope=np.degrees(np.arctan(np.hypot(dx,dy))).astype('float32');slope[~np.isfinite(slope)]=ND;slope[[0,-1],:]=ND;slope[:,[0,-1]]=ND
 for name,a,unit in [('elevation_m',dem,'m'),('slope_deg',slope,'degree')]:
  with rio.open(OUT/(name+'.tif'),'w',driver='GTiff',height=h,width=w,count=1,dtype='float32',crs='EPSG:32643',transform=tr,nodata=ND,compress='deflate',predictor=3,tiled=True) as dst:
   dst.write(a,1);dst.set_band_unit(1,unit);dst.update_tags(source='User-supplied AWS Terrain Tiles HGT',method='Bilinear reprojection to UTM 43N; slope from 30 m central differences')
 wm=wards.to_crs(32643);cross=pd.read_csv(GIS/'sample_centroid_ward_matches.csv');points=gpd.GeoSeries(gpd.points_from_xy(cross.longitude,cross.latitude),crs=4326).to_crs(32643);rows=[]
 with rio.open(OUT/'elevation_m.tif') as es,rio.open(OUT/'slope_deg.tif') as ss:
  for _,r in wm.iterrows():
   d={k:r[k] for k in ['id','corporation','ward_id','ward_name']}
   for name,src in [('elevation_m',es),('slope_deg',ss)]:
    a,at=mask(src,[mapping(r.geometry)],crop=True,filled=False);a=a[0];vals=a.compressed();expected=int(geometry_mask([mapping(r.geometry)],out_shape=a.shape,transform=at,invert=True).sum())
    d[name+'_pixels']=len(vals);d[name+'_coverage_pct']=round(100*len(vals)/expected,4) if expected else None
    for k,fn in [('min',np.min),('mean',np.mean),('max',np.max)]:d[name+'_'+k]=round(float(fn(vals)),3) if len(vals) else None
   rows.append(d)
  xy=[(p.x,p.y) for p in points];cross['dem_elevation_m']=[round(float(a[0]),3) for a in es.sample(xy)];cross['dem_slope_deg']=[round(float(a[0]),3) for a in ss.sample(xy)]
 df=pd.DataFrame(rows);df.to_csv(OUT/'ward_terrain_statistics.csv',index=False);cross.to_csv(OUT/'monitoring_centroid_terrain.csv',index=False)
 assert len(df)==369 and (df[['elevation_m_coverage_pct','slope_deg_coverage_pct']]==100).all().all() and (cross[['dem_elevation_m','dem_slope_deg']]!=ND).all().all()
 display=gpd.read_file(PUBLIC/'gba_wards.geojson');print('display cols',display.columns,flush=True);display=display.merge(df[['id','elevation_m_mean','slope_deg_mean']],on='id',how='left',validate='one_to_one');assert len(display)==369 and display.elevation_m_mean.notna().all();display.to_file(PUBLIC/'ward_terrain.geojson',driver='GeoJSON')
 extent=[tr.c,tr.c+w*tr.a,tr.f+h*tr.e,tr.f]
 for name,a,cmap,unit in [('elevation_m',dem,'terrain','Elevation (m)'),('slope_deg',slope,'viridis','Slope (degrees)')]:
  fig,ax=plt.subplots(figsize=(10,10));aa=np.ma.masked_equal(a,ND);im=ax.imshow(aa,extent=extent,cmap=cmap,origin='upper',vmin=float(np.percentile(aa.compressed(),1)) if name=='elevation_m' else 0,vmax=float(np.percentile(aa.compressed(),99)) if name=='elevation_m' else 20)
  wm.boundary.plot(ax=ax,color='#303030',linewidth=.22,alpha=.6);ax.scatter(points.x,points.y,s=12,c='white',edgecolors='black',linewidths=.6,zorder=4);ax.set_xlim(wm.total_bounds[[0,2]]+[-500,500]);ax.set_ylim(wm.total_bounds[[1,3]]+[-500,500]);ax.set_aspect('equal');ax.set_xlabel('Easting (m) · UTM 43N');ax.set_ylabel('Northing (m)');ax.set_title('Bengaluru · '+unit+'\n30 m terrain, Dec 2025 GBA ward outlines',fontsize=14);fig.colorbar(im,ax=ax,shrink=.68,label=unit,extend='both' if name=='elevation_m' else 'max');fig.text(.1,.025,'Source: supplied AWS Terrain Tiles HGT; white points: approximate monitoring centroids.\nColours clipped for display. Not a flood risk map.',fontsize=9);fig.savefig(OUT/(name+'_map.png'),dpi=180,bbox_inches='tight');plt.close(fig)
 audit={'source_tiles':sources,'crs':'EPSG:32643','resolution_m':30,'raster_width':w,'raster_height':h,'ward_count':len(df),'wards_with_complete_pixel_coverage':int((df[['elevation_m_coverage_pct','slope_deg_coverage_pct']]==100).all(axis=1).sum()),'centroid_count':len(cross),'ward_elevation_range_m':[float(df.elevation_m_min.min()),float(df.elevation_m_max.max())],'ward_slope_range_deg':[float(df.slope_deg_min.min()),float(df.slope_deg_max.max())],'model_updated':False,'note':'Source product is AWS Terrain Tiles HGT; exact underlying DEM version/vertical datum not independently verified. Not surveyed bare-earth elevations.'}
 (OUT/'terrain_audit.json').write_text(json.dumps(audit,indent=2));print(json.dumps(audit,indent=2));print(cross[['sample_zone','dem_elevation_m','dem_slope_deg']].to_string(index=False))
if __name__=='__main__':main()
