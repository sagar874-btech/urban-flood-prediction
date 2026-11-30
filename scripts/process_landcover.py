"""Crop WorldCover; native pixel fractions, not imperviousness."""
from pathlib import Path
import sys, json, math, hashlib
import numpy as np, pandas as pd, geopandas as gpd, rasterio as rio
from rasterio.windows import from_bounds, Window
from rasterio.mask import mask
from rasterio.features import geometry_mask
from shapely.geometry import mapping
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'data/landcover'; OUT.mkdir(exist_ok=True); GIS=ROOT/'data/geojson'; PUBLIC=ROOT/'frontend/public/gis'
classes={10:'tree_cover',20:'shrubland',30:'grassland',40:'cropland',50:'built_up',60:'bare_sparse',70:'snow_ice',80:'permanent_water',90:'herbaceous_wetland',95:'mangroves',100:'moss_lichen'}
colors=['#006400','#ffbb22','#ffff4c','#f096ff','#fa0000','#b4b4b4','#f0f0f0','#0064c8','#0096a0','#00cf75','#fae6a0']
source=Path(sys.argv[1]); wards=gpd.read_file(GIS/'gba_wards_2025_analysis.geojson'); assert wards.is_valid.all() and wards.crs.to_epsg()==4326
x0,y0,x1,y1=wards.total_bounds; b=(x0-.005,y0-.005,x1+.005,y1+.005)
with rio.open(source) as s:
 tags=s.tags(); assert tags['product_version']=='V2.0.0' and s.crs.to_epsg()==4326 and s.bounds.left<=b[0] and s.bounds.bottom<=b[1] and s.bounds.right>=b[2] and s.bounds.top>=b[3]
 w=from_bounds(*b,transform=s.transform); c=math.floor(w.col_off);r=math.floor(w.row_off);w=Window(c,r,math.ceil(w.col_off+w.width)-c,math.ceil(w.row_off+w.height)-r);z=s.read(1,window=w);tr=s.window_transform(w);assert set(np.unique(z)).issubset(set(classes)|{0})
 with rio.open(OUT/'bengaluru_worldcover_2021.tif','w',driver='GTiff',height=z.shape[0],width=z.shape[1],count=1,dtype='uint8',crs=s.crs,transform=tr,nodata=0,tiled=True,compress='deflate') as dst:
  dst.write(z,1);dst.update_tags(**tags);dst.write_colormap(1,{k:tuple(bytes.fromhex(v[1:]))+(255,) for k,v in zip(classes,colors)})
rows=[]
with rio.open(OUT/'bengaluru_worldcover_2021.tif') as s:
 for _,r in wards.iterrows():
  ar,at=mask(s,[mapping(r.geometry)],crop=True,filled=False);ar=ar[0];v=ar.compressed();expected=int(geometry_mask([mapping(r.geometry)],out_shape=ar.shape,transform=at,invert=True).sum());cnt=np.bincount(v,minlength=101);d={k:r[k] for k in ['id','corporation','ward_id','ward_name']};d.update(valid_pixels=len(v),expected_pixels=expected,coverage_pct=100*len(v)/expected)
  for k,n in classes.items():d[n+'_pixels']=int(cnt[k]);d[n+'_pct']=round(100*cnt[k]/len(v),6)
  rows.append(d)
 cross=pd.read_csv(GIS/'sample_centroid_ward_matches.csv');cross['worldcover_point_class']=[int(v[0]) for v in s.sample(list(zip(cross.longitude,cross.latitude)))];cross['worldcover_point_label']=cross.worldcover_point_class.map(classes);zz=s.read(1,out_shape=(min(1800,s.height),min(1800,s.width)),resampling=rio.enums.Resampling.nearest);extent=[s.bounds.left,s.bounds.right,s.bounds.bottom,s.bounds.top]
df=pd.DataFrame(rows);assert len(df)==369 and (df.coverage_pct==100).all() and cross.worldcover_point_label.notna().all();df.to_csv(OUT/'ward_landcover_statistics.csv',index=False)
cross["ward_id"]=cross.ward_id.astype(str);df["ward_id"]=df.ward_id.astype(str)
cross=cross.merge(df[['corporation','ward_id','built_up_pct','tree_cover_pct','permanent_water_pct']],on=['corporation','ward_id'],how='left',validate='many_to_one');assert len(cross)==12 and cross.built_up_pct.notna().all();cross.to_csv(OUT/'monitoring_landcover.csv',index=False)
display=gpd.read_file(PUBLIC/'gba_wards.geojson').merge(df[['id','built_up_pct']],on='id',how='left',validate='one_to_one');assert len(display)==369 and display.built_up_pct.notna().all();display.to_file(PUBLIC/'ward_landcover.geojson',driver='GeoJSON')
idx=np.zeros(256,dtype=np.uint8)
for i,k in enumerate(classes,1):idx[k]=i
fig,ax=plt.subplots(figsize=(10,9));ax.imshow(idx[zz],extent=extent,origin='upper',cmap=ListedColormap(['white']+colors),vmin=0,vmax=11,interpolation='nearest');wards.boundary.plot(ax=ax,color='#303030',linewidth=.22,alpha=.6);ax.scatter(cross.longitude,cross.latitude,s=12,c='white',edgecolors='black',linewidths=.5);ax.set_xlim(x0-.005,x1+.005);ax.set_ylim(y0-.005,y1+.005);ax.set_xlabel('Longitude (°E)');ax.set_ylabel('Latitude (°N)');ax.set_title('Bengaluru land cover · ESA WorldCover 2021\nDec 2025 GBA ward outlines');ax.legend(handles=[Patch(facecolor=c,label=n.replace('_',' ').title()) for n,c in zip(classes.values(),colors) if df[n+'_pixels'].sum()>0],loc='upper center',bbox_to_anchor=(.5,-.09),ncol=3,fontsize=8);fig.text(.08,.01,'ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021)\nprocessed by ESA WorldCover consortium · CC BY 4.0. White points: approximate monitoring centroids.',fontsize=8);fig.savefig(OUT/'landcover_map.png',dpi=180,bbox_inches='tight',pad_inches=.2);plt.close(fig)
totals={n:int(df[n+'_pixels'].sum()) for n in classes.values()};audit={'source':source.name,'sha256':hashlib.file_digest(source.open('rb'),'sha256').hexdigest(),'metadata':tags,'crop_shape':list(z.shape),'ward_count':len(df),'complete_wards':int((df.coverage_pct==100).sum()),'monitoring_points':len(cross),'total_ward_pixels':int(df.valid_pixels.sum()),'class_pixel_totals':totals,'class_pixel_pct':{n:100*v/df.valid_pixels.sum() for n,v in totals.items()},'method':'native geographic pixel-centre inclusion; approximate area fractions; 2021 land cover over Dec 2025 wards; not measured imperviousness','model_updated':False};(OUT/'landcover_audit.json').write_text(json.dumps(audit,indent=2));print(json.dumps({k:audit[k] for k in ['crop_shape','ward_count','complete_wards','total_ward_pixels','class_pixel_pct']},indent=2));print(cross[['sample_zone','built_up_pct','worldcover_point_label']].to_string(index=False))
