"""Exploratory ward features; no hydraulic capacity or validated flow claims."""
from pathlib import Path
import geopandas as gpd
import pandas as pd
import numpy as np
import rasterio
from rasterio.features import geometry_mask
from scipy.ndimage import maximum_filter, minimum_filter
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'data'
def main():
    wards=gpd.read_file(D/'geojson/gba_wards_2025_analysis.geojson').to_crs(32643)
    drains=gpd.read_file(D/'geojson/stormwater_drains.geojson').to_crs(32643)
    from shapely import union_all, intersection, length
    idx=drains.sindex
    rows=[]
    with rasterio.open(D/'terrain/elevation_m.tif') as src:
        assert src.crs.to_epsg()==32643
        dem=src.read(1,masked=True).filled(np.nan).astype(float)
        relief=maximum_filter(dem,size=7)-minimum_filter(dem,size=7)
        for _,w in wards.iterrows():
            area=w.geometry.area/1e6
            hits=idx.query(w.geometry,predicate='intersects')
            parts=intersection(drains.geometry.iloc[hits].to_numpy(),w.geometry)
            km=float(length(union_all(parts)))/1000 if len(parts) else 0.
            mask=geometry_mask([w.geometry],out_shape=dem.shape,transform=src.transform,invert=True)
            values=relief[mask & np.isfinite(relief)]
            rows.append({'id':w.id,'ward_area_km2':area,'mapped_drain_length_km':km,'mapped_drain_density_km_km2':km/area,'local_relief_210m_mean':float(np.mean(values)) if len(values) else np.nan})
    df=pd.DataFrame(rows)
    assert len(df)==369 and df.id.is_unique and np.isfinite(df.select_dtypes('number')).all().all()
    df.to_csv(D/'geojson/ward_research_features.csv',index=False)
    summary=pd.read_csv(D/'historical_evidence/groundsource/ward_report_summary.csv').merge(df,on='id',validate='one_to_one')
    summary['report_polygons_per_km2']=summary.report_polygons/summary.ward_area_km2
    summary.to_csv(D/'historical_evidence/groundsource/ward_report_density.csv',index=False)
    print('Derived',len(df),'wards; total clipped drain length',df.mapped_drain_length_km.sum())
if __name__=='__main__': main()
