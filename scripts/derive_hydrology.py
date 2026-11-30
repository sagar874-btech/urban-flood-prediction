"""Exploratory priority-flood/D8 routing on cropped 30m DEM; not a hydraulic model.
Outlet boundary and nodata cells are open; urban pipes and channel capacity absent.
"""
from pathlib import Path
import heapq
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
import geopandas as gpd
from numba import njit
ROOT=Path(__file__).resolve().parents[1]; DATA=ROOT/'data'

@njit
def routing(dem, valid, cell):
    h,w=dem.shape; n=h*w
    z=dem.ravel(); ok=valid.ravel(); filled=z.copy(); seen=np.zeros(n,np.uint8); parent=np.full(n,-1,np.int64); order=np.empty(n,np.int64); rank=np.full(n,-1,np.int64)
    dy=np.array([-1,-1,0,1,1,1,0,-1]); dx=np.array([0,1,1,1,0,-1,-1,-1]); dist=np.array([1.,2**.5,1.,2**.5,1.,2**.5,1.,2**.5])*cell
    heap=[(0.,-1)];heap.pop()
    for i in range(n):
        if not ok[i]: continue
        y=i//w;x=i%w; edge=y==0 or y==h-1 or x==0 or x==w-1
        if not edge:
            for d in range(8):
                if not ok[(y+dy[d])*w+x+dx[d]]: edge=True;break
        if edge:
            seen[i]=1;heapq.heappush(heap,(float(z[i]),i))
    count=0
    while heap:
        elev,i=heapq.heappop(heap);order[count]=i;rank[i]=count;count+=1
        y=i//w;x=i%w
        for d in range(8):
            yy=y+dy[d];xx=x+dx[d]
            if yy<0 or yy>=h or xx<0 or xx>=w: continue
            j=yy*w+xx
            if not ok[j] or seen[j]: continue
            seen[j]=1;parent[j]=i;filled[j]=max(z[j],elev);heapq.heappush(heap,(float(filled[j]),j))
    flow=np.full(n,-1,np.int64); direction=np.zeros(n,np.uint8); accum=np.zeros(n,np.float64); slope=np.zeros(n,np.float64)
    for k in range(count):
        i=order[k];y=i//w;x=i%w;best=0.;target=parent[i];dd=0
        for d in range(8):
            yy=y+dy[d];xx=x+dx[d]
            if yy<0 or yy>=h or xx<0 or xx>=w: continue
            j=yy*w+xx
            if not ok[j] or rank[j]>=rank[i]: continue
            g=(filled[i]-filled[j])/dist[d]
            if g>best: best=g;target=j;dd=d+1
            elif target==j and dd==0: dd=d+1
        flow[i]=target;direction[i]=dd if target>=0 else 0;accum[i]=1.;slope[i]=best
    for k in range(count-1,-1,-1):
        i=order[k];j=flow[i]
        if j>=0: accum[j]+=accum[i]
    return filled.reshape(h,w),direction.reshape(h,w),accum.reshape(h,w),slope.reshape(h,w),count

def main():
    out=DATA/'terrain/hydrology';out.mkdir(exist_ok=True)
    with rasterio.open(DATA/'terrain/elevation_m.tif') as s:
        raw=s.read(1,masked=True); dem=raw.filled(-9999).astype(np.float64);valid=~np.ma.getmaskarray(raw); profile=s.profile.copy();transform=s.transform;crs=s.crs
    cell=abs(transform.a); assert cell==abs(transform.e)
    fill,dir,acc,slope,n=routing(dem,valid,cell);assert n==valid.sum()
    depth=fill-dem;twi=np.log(np.maximum(acc*cell,cell)/np.maximum(slope,.001))
    grids={'depression_fill_depth_m':depth,'flow_accumulation_cells':acc,'twi_proxy':twi,'flow_direction_d8':dir}
    for name,array in grids.items():
        nodata=-9999.;v=np.where(valid,array,nodata).astype('float32'); p=profile.copy();p.update(dtype='float32',nodata=nodata,compress='deflate',predictor=3)
        with rasterio.open(out/(name+'.tif'),'w',**p) as dest:dest.write(v,1)
    wards=gpd.read_file(DATA/'geojson/gba_wards_2025_analysis.geojson').to_crs(crs)
    ids=rasterize([(geom,i+1) for i,geom in enumerate(wards.geometry)],out_shape=dem.shape,transform=transform,fill=0,dtype='int32')
    rows=[]
    for i,w in wards.iterrows():
        m=(ids==i+1)&valid
        rows.append({'id':w.id,'fill_depth_mean_m':float(depth[m].mean()),'flow_accumulation_p95_cells':float(np.percentile(acc[m],95)),'twi_proxy_mean':float(twi[m].mean())})
    df=pd.DataFrame(rows);assert np.isfinite(df.select_dtypes('number')).all().all();df.to_csv(out/'ward_hydrology.csv',index=False)
    assert np.all(depth[valid]>=0) and np.isclose(acc[valid & (dir==0)].sum(),valid.sum())
    (out/'README.md').write_text('Exploratory topography only: priority flood fills depressions; D8 routes downhill on filled DEM with flat routing via priority-flood parent; 0 outlet, clockwise 1=N to 8=NW. TWI proxy = ln(specific contributing area / max(routed slope, 0.001)). Open raster/nodata edges truncate upstream catchments. No culverts, pipes, capacity or calibrated hydraulic model. Depression fill depth is not predicted inundation depth. Not operational features.\n')
    print('Hydrology valid cells:',n,'wards:',len(df),'outlet cell balance:',acc[valid & (dir==0)].sum())
if __name__=='__main__':main()
