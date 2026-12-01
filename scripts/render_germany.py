"""Re-render national cached fields; clip the image, not the sampling origins."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'));sys.path.insert(0,str(ROOT))
import json
from datetime import datetime,timezone
import numpy as np
from PIL import Image
from shapely.geometry import shape
from shapely import contains_xy,transform
from pyproj import Transformer
from scripts.build_germany import numeric_png
from scripts.heatmap import colorize
from scripts.import_osm import save_json
from scripts.network_access import MAX_ORIGIN_CONNECTOR_M, NetworkAccess, load_components, route_costs

def main():
    data=ROOT/'data/processed/germany'
    manifest=json.loads((ROOT/'web/data/germany.json').read_text(encoding='utf-8'))
    active=np.load(data/'active.npy',mmap_mode='r')
    x=np.load(data/'x.npy',mmap_mode='r');y=np.load(data/'y.npy',mmap_mode='r')
    print('Räumlicher Index für gespeicherte Entfernungsfelder',flush=True)
    labels, main_component = load_components(data)
    access = NetworkAccess(x, y, active, labels, main_component)
    project=Transformer.from_crs(4326,25832,always_xy=True)
    merc=Transformer.from_crs(4326,3857,always_xy=True)
    merc_utm=Transformer.from_crs(3857,25832,always_xy=True)
    checks=[]
    for region in manifest['regions']:
        directory=ROOT/'web'/region['root']
        report=json.loads((directory/'report.json').read_text(encoding='utf-8'))
        feature=json.loads((directory/'boundaries.geojson').read_text(encoding='utf-8'))['features'][0]
        geometry=shape(feature['geometry']);utm=transform(geometry,project.transform,interleaved=False)
        minx,miny,maxx,maxy=utm.bounds
        minx,miny=np.floor(np.array([minx,miny])/1000)*1000;maxx,maxy=np.ceil(np.array([maxx,maxy])/1000)*1000
        xx,yy=np.meshgrid(np.arange(minx+500,maxx,1000),np.arange(maxy-500,miny,-1000))
        mask=contains_xy(utm,xx,yy)
        nearest, connectors = access.candidates(np.c_[xx.ravel(), yy.ravel()], MAX_ORIGIN_CONNECTOR_M)
        west,south,east,north=geometry.bounds;mw,ms=merc.transform(west,south);me,mn=merc.transform(east,north)
        width=640;height=max(200,int(width*(mn-ms)/(me-mw)))
        mx,my=np.meshgrid(np.linspace(mw,me,width),np.linspace(mn,ms,height));ux,uy=merc_utm.transform(mx,my)
        ix=np.floor((ux-minx)/1000).astype(int);iy=np.floor((maxy-uy)/1000).astype(int)
        inside=contains_xy(utm,ux,uy)&(ix>=0)&(ix<xx.shape[1])&(iy>=0)&(iy<xx.shape[0])
        ix,iy=np.clip(ix,0,xx.shape[1]-1),np.clip(iy,0,xx.shape[0]-1)
        recovered=0
        for category,stats in report['categories'].items():
            field_index=json.loads((data/'fields.json').read_text(encoding='utf-8')) if (data/'fields.json').exists() else {}
            field=np.load(data/field_index.get(category,{}).get('distance',f'{category}.distance.npy'),mmap_mode='r')
            values = route_costs(field, nearest, connectors).min(axis=-1).reshape(xx.shape)
            assert int((np.isfinite(values)&mask).sum())==stats['computed_cells']
            previous=np.asarray(Image.open(directory/f'values-{category}.png'))[...,3]
            sampled=values[iy,ix];numeric=numeric_png(sampled,inside)
            recovered+=int(((previous==128)&(numeric[...,3]==255)).sum())
            Image.fromarray(colorize(sampled,inside)).save(directory/f'heat-{category}.png')
            Image.fromarray(numeric).save(directory/f'values-{category}.png')
            np.save(data/f"{region['id']}.{category}.grid.npy",values.astype(np.float32))
        report['presentation_updated_at']=datetime.now(timezone.utc).isoformat()
        report['grid']['boundary_sampling']='Display clipped to state; grid origins may be immediately across its border.'
        save_json(directory/'report.json',report)
        checks.append({'region':region['id'],'recovered_border_samples':recovered,'native_known_counts_unchanged':True})
        print(f"Randdarstellung geprüft: {region['name']} ({recovered:,} Stichproben ergänzt)",flush=True)
    save_json(ROOT/'docs/boundary-render-check.json',{'status':'passed','regions':checks})

if __name__=='__main__':main()
