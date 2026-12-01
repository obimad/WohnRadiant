"""Small national 4-km package, derived from the existing shared distance fields."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'));sys.path.insert(0,str(ROOT))
import json,argparse
from datetime import datetime,timezone
import numpy as np
from PIL import Image
from shapely.geometry import shape,mapping
from shapely.ops import unary_union
from shapely import contains_xy,transform
from pyproj import Transformer
from scripts.build_germany import numeric_png
from scripts.catalog import CATALOG,FAMILIES,GROUPS
from scripts.heatmap import COLORS,BREAKS,VISUALIZATION,colorize
from scripts.import_osm import save_json
from scripts.network_access import MAX_ORIGIN_CONNECTOR_M, NetworkAccess, load_components, route_costs

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--manifest',default='germany.json');args=parser.parse_args()
    data=ROOT/'data/processed/germany';web=ROOT/'web'
    manifest=json.loads((web/'data'/args.manifest).read_text(encoding='utf-8'))
    boundaries=json.loads((data/'states.geojson').read_text(encoding='utf-8'))
    geometry=unary_union([shape(row['geometry']) for row in boundaries['features']])
    project=Transformer.from_crs(4326,25832,always_xy=True);utm=transform(geometry,project.transform,interleaved=False)
    step=4000
    minx,miny,maxx,maxy=utm.bounds
    minx,miny=np.floor(np.array([minx,miny])/step)*step;maxx,maxy=np.ceil(np.array([maxx,maxy])/step)*step
    xx,yy=np.meshgrid(np.arange(minx+step/2,maxx,step),np.arange(maxy-step/2,miny,-step))
    mask=contains_xy(utm,xx,yy)
    print(f'Deutschlandübersicht: {mask.sum():,} Rastermittelpunkte, 4 × 4 km',flush=True)
    active=np.load(data/'active.npy',mmap_mode='r');x=np.load(data/'x.npy',mmap_mode='r');y=np.load(data/'y.npy',mmap_mode='r')
    labels, main_component = load_components(data)
    access = NetworkAccess(x, y, active, labels, main_component)
    nearest, connectors = access.candidates(np.c_[xx.ravel(), yy.ravel()], MAX_ORIGIN_CONNECTOR_M)
    del access
    merc=Transformer.from_crs(4326,3857,always_xy=True);merc_utm=Transformer.from_crs(3857,25832,always_xy=True)
    west,south,east,north=geometry.bounds;mw,ms=merc.transform(west,south);me,mn=merc.transform(east,north)
    width=640;height=int(width*(mn-ms)/(me-mw))
    mx,my=np.meshgrid(np.linspace(mw,me,width),np.linspace(mn,ms,height));ux,uy=merc_utm.transform(mx,my)
    ix=np.floor((ux-minx)/step).astype(int);iy=np.floor((maxy-uy)/step).astype(int)
    inside=contains_xy(utm,ux,uy)&(ix>=0)&(ix<xx.shape[1])&(iy>=0)&(iy<xx.shape[0]);ix,iy=np.clip(ix,0,xx.shape[1]-1),np.clip(iy,0,xx.shape[0]-1)
    version=manifest['regions'][0]['root'].rstrip('/').split('/')[-2]
    root=f'data/overview/{version}-4km/';out=web/root;out.mkdir(parents=True,exist_ok=True)
    imported=json.loads((data/'import_report.json').read_text(encoding='utf-8'))
    reports=[json.loads((web/region['root']/'report.json').read_text(encoding='utf-8')) for region in manifest['regions']]
    report={**reports[0],**imported,'region_id':'DE','region_name':'Deutschland','category_specs':CATALOG,'family_specs':FAMILIES,'group_specs':GROUPS,
            'built_at':datetime.now(timezone.utc).isoformat(),'grid':{'crs':'EPSG:25832','step_m':step,'valid_cells':int(mask.sum()),'width':xx.shape[1],'height':xx.shape[0]},
            'image_coordinates':[[west,north],[east,north],[east,south],[west,south]],'categories':{},'colors':COLORS,'breaks_minutes':BREAKS,'breaks_km':[value*4/60 for value in BREAKS],
            'visualization':VISUALIZATION,'regions':manifest['regions'],'unclassified_count':imported['categories'].get('unclassified',0)}
    report['limitations']=[*reports[0]['limitations'],'Deutschlandübersicht: 4 × 4-km-Zellmittelpunkte; Landesansichten: 1 × 1 km. Grobe Rasterwerte sind keine Adressbewertung.']
    for category in CATALOG:
        field_index=json.loads((data/'fields.json').read_text(encoding='utf-8')) if (data/'fields.json').exists() else {}
        field=np.load(data/field_index.get(category,{}).get('distance',f'{category}.distance.npy'),mmap_mode='r')
        values = route_costs(field, nearest, connectors).min(axis=-1).reshape(xx.shape)
        sampled=values[iy,ix]
        Image.fromarray(colorize(sampled,inside)).save(out/f'heat-{category}.png')
        Image.fromarray(numeric_png(sampled,inside)).save(out/f'values-{category}.png')
        own=sum(row['categories'][category]['in_region'] for row in reports)
        total=reports[0]['categories'][category]['total'];routable=reports[0]['categories'][category]['routable'];known=np.isfinite(values)&mask
        report['categories'][category]={'in_region':own,'total':total,'outside':total-own,'routable':routable,'unconnected':total-routable,'computed_cells':int(known.sum()),'missing_cells':int((mask&~known).sum())}
    save_json(out/'report.json',report)
    overview=json.loads((web/'data/germany.geojson').read_text(encoding='utf-8'))
    save_json(out/'boundaries.geojson',overview)
    for name in ['roads','water']:save_json(out/f'{name}.geojson',{'type':'FeatureCollection','features':[]})
    energy_path=data/'energy.geojson'
    if energy_path.exists():
        energy=json.loads(energy_path.read_text(encoding='utf-8'))
        for feature in energy['features']:feature['geometry']=mapping(shape(feature['geometry']).simplify(.0005,preserve_topology=True))
        save_json(out/'energy.geojson',energy)
    manifest['overview']={'ready':True,'root':root,'step_m':step}
    save_json(web/'data'/args.manifest,manifest)
    print(json.dumps({'status':'complete','categories':len(CATALOG),'step_m':step,'valid_cells':int(mask.sum()),'root':root}),flush=True)

if __name__=='__main__':main()
