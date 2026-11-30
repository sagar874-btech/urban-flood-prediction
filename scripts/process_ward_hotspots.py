"""Prepare supplied ward and hotspot layers; no event labels are inferred."""
import argparse, collections, csv, hashlib, json, shutil
from pathlib import Path
import xml.etree.ElementTree as ET
from shapely import make_valid
from shapely.geometry import shape, mapping, MultiPolygon, Point
from shapely.ops import transform, unary_union
from shapely.strtree import STRtree
from pyproj import Transformer

def polygon_parts(g):
    if g.geom_type == 'Polygon': return [g]
    if hasattr(g, 'geoms'): return [p for sub in g.geoms for p in polygon_parts(sub)]
    return []

def main():
    p=argparse.ArgumentParser(); p.add_argument('--wards',type=Path,required=True); p.add_argument('--prone',type=Path,required=True); p.add_argument('--low',type=Path,required=True); p.add_argument('--vulnerable',type=Path,required=True); a=p.parse_args()
    root=Path(__file__).resolve().parents[1]; out=root/'data/geojson'; raw=out/'source_wards_hotspots'; raw.mkdir(exist_ok=True); public=root/'frontend/public/gis'; public.mkdir(exist_ok=True,parents=True)
    sources={};
    for label, src in vars(a).items():
        dst=raw/(label+('.geojson' if label=='wards' else '.kml'))
        if src.resolve()!=dst.resolve(): shutil.copyfile(src,dst)
        sources[label]={'original_name':src.name,'sha256':hashlib.sha256(dst.read_bytes()).hexdigest()}
    d=json.loads(a.wards.read_text(encoding='utf-8')); proj=Transformer.from_crs(4326,32643,always_xy=True).transform
    fs=[]; gs=[]; repairs=[]; areas=[]; ids=set()
    for f in d['features']:
        props=f['properties']; key=(props['Corporation'],props['ward_id']); assert key not in ids; ids.add(key)
        original=shape(f['geometry']); g=unary_union(polygon_parts(make_valid(original)))
        if not g.is_valid or g.is_empty or g.geom_type not in ('Polygon','MultiPolygon'): raise ValueError(key)
        if not original.is_valid or original.geom_type=='GeometryCollection': repairs.append({'id':props['id'],'original_type':original.geom_type,'original_valid':original.is_valid,'derived_type':g.geom_type})
        w={'id':props['id'],'corporation':key[0],'ward_id':key[1],'ward_name':props['ward_name'],'boundary_vintage':'2025-12 (source metadata)','source':'Supplied NOTF GBA ward dataset','geometry_repaired':not original.is_valid}
        fs.append({'type':'Feature','geometry':mapping(g),'properties':w}); gs.append(g); areas.append(transform(proj,g))
    tree=STRtree(gs); ptree=STRtree(areas); overlaps=[]
    for i,g in enumerate(areas):
        for j in ptree.query(g):
            j=int(j)
            if j<=i: continue
            inter=g.intersection(areas[j]); ar=inter.area
            if ar>0.01: overlaps.append({'ward_a':fs[i]['properties']['id'],'ward_b':fs[j]['properties']['id'],'overlap_m2':round(ar,4)})
    def match(g):
        hits=[int(i) for i in tree.query(g) if gs[int(i)].covers(g)]
        return hits
    points=[]; stats={}; counts=collections.Counter(); rows=[]
    for cat,src in [('flood_prone',a.prone),('low_lying',a.low),('flood_vulnerable',a.vulnerable)]:
        r=ET.parse(src).getroot(); stats[cat]=collections.Counter(); seen=set()
        for pm in r.findall('.//{*}Placemark'):
            vals={e.attrib['name']:e.text for e in pm.findall('.//{*}SimpleData')}; xy=pm.find('.//{*}Point/{*}coordinates').text.strip().split(','); lon,lat=map(float,xy[:2]); g=Point(lon,lat)
            if not (77.2<=lon<=78 and 12.6<=lat<=13.5): stats[cat]['excluded_out_of_region']+=1; continue
            hits=match(g); stats[cat]['records']+=1; stats[cat]['unique_match' if len(hits)==1 else 'outside' if not hits else 'ambiguous']+=1
            seen.add((lon,lat)); w=fs[hits[0]]['properties'] if len(hits)==1 else {}; name=(vals.get('LocationName') or pm.findtext('{*}name') or '').strip();
            props={'category':cat,'name':name,'source_id':vals.get('OBJECTID'),'source_ward_name':vals.get('WARD_NAME'),'source_ward_number':vals.get('WARDNO'),'matched_ward':w.get('ward_name'),'matched_ward_id':w.get('ward_id'),'corporation':w.get('corporation'),'match_count':len(hits),'source':'KSRSAC via OpenCity (supplied KML)','is_timed_event':False}
            points.append({'type':'Feature','geometry':mapping(g),'properties':props}); rows.append({**props,'longitude':lon,'latitude':lat})
            if w: counts[(w['id'],cat)]+=1
        stats[cat]['distinct_coordinates']=len(seen)
    def save(path, features): path.write_text(json.dumps({'type':'FeatureCollection','features':features},ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    save(out/'gba_wards_2025_analysis.geojson',fs); save(out/'flood_hotspots.geojson',points)
    # Display simplification is separate from spatial analysis. Keep all point locations.
    display=[]
    for f,g in zip(fs,gs): display.append({**f,'geometry':mapping(g.simplify(0.00003,preserve_topology=True))})
    save(public/'gba_wards.geojson',display); save(public/'flood_hotspots.geojson',points)
    def write_csv(path, data):
        with path.open('w',newline='',encoding='utf-8') as file:
            w=csv.DictWriter(file,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
    write_csv(out/'hotspot_ward_matches.csv',rows)
    summary=[{**f['properties'],'area_km2':round(g.area/1e6,4),**{cat:counts[(f['properties']['id'],cat)] for cat in stats}} for f,g in zip(fs,areas)]
    write_csv(out/'ward_hotspot_summary.csv',summary)
    if overlaps: write_csv(out/'ward_overlap_pairs.csv',overlaps)
    zones=json.loads((out/'sample_zones.geojson').read_text())['features']; matched=[]
    for z in zones:
        center=shape(z['geometry']).centroid; hits=match(center); w=fs[hits[0]]['properties'] if len(hits)==1 else {}; matched.append({'sample_zone':z['properties']['name'],'longitude':center.x,'latitude':center.y,'ward_name':w.get('ward_name'),'ward_id':w.get('ward_id'),'corporation':w.get('corporation'),'match_count':len(hits)})
    write_csv(out/'sample_centroid_ward_matches.csv',matched)
    audit={'sources':sources,'metadata':d.get('metadata'),'ward_count':len(fs),'corporations':dict(collections.Counter(f['properties']['corporation'] for f in fs)),'invalid_original':sum(not r['original_valid'] for r in repairs),'normalised_geometry_collections':sum(r['original_type']=='GeometryCollection' for r in repairs),'valid_derived':len(fs),'repairs':repairs,'overlap_pairs_gt_0_01_m2':len(overlaps),'overlap_pairs_gt_1_m2':sum(r['overlap_m2']>1 for r in overlaps),'overlap_pairs_gt_100_m2':sum(r['overlap_m2']>100 for r in overlaps),'largest_overlap_m2':max((r['overlap_m2'] for r in overlaps),default=0),'hotspot_counts':{k:dict(v) for k,v in stats.items()},'distinct_coordinates_across_layers':len({tuple(f['geometry']['coordinates']) for f in points}),'sample_centroids_unique_ward':sum(r['match_count']==1 for r in matched),'timed_flood_labels':0,'independent_boundary_comparison':'not performed','training_model_changed':False}
    (out/'ward_hotspot_validation.json').write_text(json.dumps(audit,indent=2)); print(json.dumps(audit,indent=2))
    # Report map: geometrically derived ward borders and source point layers.
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(10,9)); palette={'flood_prone':'#b91c1c','low_lying':'#2563eb','flood_vulnerable':'#d97706'}
    for g in areas:
        for poly in polygon_parts(g):
            xx,yy=poly.exterior.xy;ax.plot(xx,yy,color='#a0a8ad',lw=.45,zorder=1)
    for cat,c in palette.items():
        pp=[transform(proj,shape(f['geometry'])) for f in points if f['properties']['category']==cat];ax.scatter([g.x for g in pp],[g.y for g in pp],s=15,c=c,alpha=.75,label=f'{cat.replace("_"," ").title()} ({len(pp)})',zorder=2)
    ax.set_aspect('equal'); ax.set_xlabel('Easting (m) · UTM 43N');ax.set_ylabel('Northing (m) · UTM 43N');ax.ticklabel_format(style='plain',useOffset=False);ax.legend(loc='upper left',fontsize=8);ax.set_title('Bengaluru ward boundaries and mapped flood-vulnerability locations',fontsize=13);fig.text(.5,.025,'Sources: supplied NOTF GBA wards (Dec 2025); KSRSAC via OpenCity KML.\nLocations are inventory points, not timed flood events or current inundation.',ha='center',fontsize=9);fig.tight_layout(rect=(0,.06,1,1));fig.savefig(out/'ward_hotspots_map.png',dpi=220);plt.close(fig)
if __name__=='__main__': main()
