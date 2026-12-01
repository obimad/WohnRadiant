"""Gemeinsame Netzberechnung und getrennte, erst bei Auswahl geladene Landesdaten."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'))
sys.path.insert(0,str(ROOT))
import gc,json,time,argparse
from concurrent.futures import ThreadPoolExecutor
from collections import deque
from datetime import datetime,timezone
from itertools import islice
import numpy as np
from PIL import Image
from scipy.sparse import load_npz
from shapely.geometry import shape,mapping
from shapely import contains_xy,transform
from pyproj import Transformer
from scripts.catalog import CATALOG,FAMILIES,GROUPS
from scripts.regions import STATES
from scripts.domain import to_targets
from scripts.heatmap import COLORS,BREAKS,VISUALIZATION,colorize,numeric_png
from scripts.import_osm import save_json
from scripts.network_access import (
    MAX_ALTERNATIVE_CONNECTOR_M, MAX_ORIGIN_CONNECTOR_M, MAX_TARGET_CONNECTOR_M,
    METRES_PER_MINUTE, NetworkAccess,
    assign_facility_approaches, load_components, route_costs,
)
from scripts.verified_sites import merge_verified_sites

DATA=ROOT/'data/processed/germany'
WEB=ROOT/'web/data'
RUN='20261130'
PACKAGES=WEB/'regions'/RUN

def clean_rows(rows,guard):
    findings=[];changed=0;checked={}
    for row in rows:
        for key,value in row.items():
            if isinstance(value,str):
                if value not in checked:
                    clean,changes=guard.bereinigen(value)
                    checked[value]=(clean,changes,guard.trigger_markieren(clean))
                clean,changes,found=checked[value];row[key]=clean
                if changes:changed+=1
                if found:findings.append({'id':row.get('id'),'field':key,'findings':found})
    return changed,findings

def target_seeds(selected):
    seeds={}
    for row in selected:
        if not row['routable']:continue
        for node,connector in row.get('access_nodes',[[row['network_node'],row['connector_m']]]):
            key=str(node);previous=seeds.get(key)
            if previous is None or connector<previous['connector_m']:seeds[key]={'id':row['id'],'connector_m':connector}
    return seeds


def category_fields(graph, sites, field_index, previous_seeds, reuse_fields=False, workers=2):
    """Keep simultaneous national fields bounded to the requested worker count."""
    reverse=graph.T.tocsr()
    graph_stamp=(DATA/'walking_graph.npz').stat().st_mtime if reuse_fields else 0
    def calculate(category):
        selected=[row for row in sites if category in row['categories']]
        seeds = target_seeds(selected)
        targets=[(int(node),seed['connector_m']/METRES_PER_MINUTE) for node,seed in seeds.items()]
        entry=field_index.get(category,{})
        cached=DATA/entry.get('distance',f'{category}.distance.npy');cached_pred=DATA/entry.get('pred',f'{category}.pred.npy')
        if reuse_fields and cached.exists() and cached_pred.exists() and min(cached.stat().st_mtime,cached_pred.stat().st_mtime)>=graph_stamp and seeds==previous_seeds.get(category):
            distance=np.load(cached,mmap_mode='r');pred=np.load(cached_pred,mmap_mode='r')
            if distance.shape!=(graph.shape[0],) or pred.shape!=distance.shape:raise ValueError('Gespeichertes Feld passt nicht zum Netz.')
            return category,selected,targets,distance,pred,True
        print(f'Berechne {category}: {len(targets):,} Ziele deutschlandweit',flush=True)
        distance,pred=to_targets(graph,targets,reverse=reverse)
        return category,selected,targets,distance,pred,False
    categories=iter(CATALOG)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending=deque(pool.submit(calculate,category) for category in islice(categories, workers))
        while pending:
            result=pending.popleft().result()
            category=next(categories,None)
            if category is not None:pending.append(pool.submit(calculate,category))
            yield result

def main():
    global RUN,PACKAGES
    parser=argparse.ArgumentParser();parser.add_argument('--reuse-fields',action='store_true');parser.add_argument('--run',default=RUN);parser.add_argument('--defer-manifest',action='store_true')
    parser.add_argument('--prepared-fields', type=Path, help='Zusätzlicher lokaler Feldindex mit passenden Zielanschlüssen')
    parser.add_argument('--workers', type=int, choices=range(1, 5), default=2)
    args=parser.parse_args()
    if args.prepared_fields is not None and not args.reuse_fields:
        parser.error('--prepared-fields erfordert --reuse-fields.')
    if not args.run.replace('-','').isalnum():raise ValueError('Ungültige Datenversion.')
    RUN=args.run;PACKAGES=WEB/'regions'/RUN
    started=time.perf_counter()
    imported=json.loads((DATA/'import_report.json').read_text(encoding='utf-8'))
    countries=json.loads((DATA/'states.geojson').read_text(encoding='utf-8'))
    sites=json.loads((DATA/'facilities.json').read_text(encoding='utf-8'))
    project=Transformer.from_crs(4326,25832,always_xy=True)
    merge_verified_sites(sites, ROOT/'data/supplements/verified-sites.json', project)
    places=json.loads((DATA/'places.json').read_text(encoding='utf-8'))
    from scripts.source_guard import load_guard
    guard = load_guard()
    edits1,found1=clean_rows(sites,guard);edits2,found2=clean_rows(places,guard)
    save_json(DATA/'input_check.json',{'changed_fields':edits1+edits2,'findings':found1+found2})
    if found1 or found2:raise RuntimeError('Fremdfeld-Befunde vor Veröffentlichung prüfen: input_check.json')
    shapes={feature['properties']['id']:shape(feature['geometry']) for feature in countries['features']}
    site_lon=np.array([r['lon'] for r in sites]);site_lat=np.array([r['lat'] for r in sites])
    place_lon=np.array([r['lon'] for r in places]);place_lat=np.array([r['lat'] for r in places])
    for code,geometry in shapes.items():
        for index in np.flatnonzero(contains_xy(geometry,site_lon,site_lat)):sites[index]['region_id']=code
        for index in np.flatnonzero(contains_xy(geometry,place_lon,place_lat)):places[index]['region_id']=code
    graph=load_npz(DATA/'walking_graph.npz')
    x,y=np.load(DATA/'x.npy',mmap_mode='r'),np.load(DATA/'y.npy',mmap_mode='r')
    lon,lat=np.load(DATA/'lon.npy',mmap_mode='r'),np.load(DATA/'lat.npy',mmap_mode='r')
    if args.reuse_fields and (DATA/'active.npy').exists():
        active=np.load(DATA/'active.npy',mmap_mode='r')
    else:
        active=np.flatnonzero((np.diff(graph.indptr)>0)|(np.asarray(graph.sum(axis=0)).ravel()>0))
        np.save(DATA/'active.npy',active)
    print(f'Baue räumlichen Index für {len(active):,} Netzknoten',flush=True)
    labels, main_component = load_components(DATA, graph)
    access = NetworkAccess(x, y, active, labels, main_component)
    nearest, connectors = access.candidates(np.array([[r['x'],r['y']] for r in sites]), np.inf)
    for i,row in enumerate(sites):
        assign_facility_approaches(row, nearest[i], connectors[i])
        row['region']=STATES.get(row.get('region_id'),'Randgebiet')
        row['name']=row['name'] or f"{CATALOG.get(row['categories'][0],{}).get('singular','Standort')} ohne Namensangabe"
    merc=Transformer.from_crs(4326,3857,always_xy=True)
    merc_utm=Transformer.from_crs(3857,25832,always_xy=True)
    regions={}
    for feature in countries['features']:
        code=feature['properties']['id'];geometry=shapes[code];utm=transform(geometry,project.transform,interleaved=False)
        minx,miny,maxx,maxy=utm.bounds;minx,miny=np.floor(np.array([minx,miny])/1000)*1000;maxx,maxy=np.ceil(np.array([maxx,maxy])/1000)*1000
        xx,yy=np.meshgrid(np.arange(minx+500,maxx,1000),np.arange(maxy-500,miny,-1000))
        mask=contains_xy(utm,xx,yy);origins=np.c_[xx.ravel(),yy.ravel()]
        indices,start_distance=access.candidates(origins, MAX_ORIGIN_CONNECTOR_M)
        start_distance=start_distance.reshape(*xx.shape,2)
        indices=indices.reshape(*xx.shape,2)
        west,south,east,north=geometry.bounds;mw,ms=merc.transform(west,south);me,mn=merc.transform(east,north)
        width=640;height=max(200,int(width*(mn-ms)/(me-mw)))
        mx,my=np.meshgrid(np.linspace(mw,me,width),np.linspace(mn,ms,height));ux,uy=merc_utm.transform(mx,my)
        ix=np.floor((ux-minx)/1000).astype(int);iy=np.floor((maxy-uy)/1000).astype(int)
        inside=contains_xy(utm,ux,uy)&(ix>=0)&(ix<xx.shape[1])&(iy>=0)&(iy<xx.shape[0])
        ix,iy=np.clip(ix,0,xx.shape[1]-1),np.clip(iy,0,xx.shape[0]-1)
        path=PACKAGES/code;path.mkdir(parents=True,exist_ok=True)
        contextual=[row for row in sites if west-.5<=row['lon']<=east+.5 and south-.35<=row['lat']<=north+.35]
        public=[{k:v for k,v in row.items() if k not in {'x','y','network_node','access_nodes'}} for row in contextual]
        save_json(path/'facilities.json',public)
        save_json(path/'places.json',[row for row in places if row.get('region_id')==code])
        save_json(path/'boundaries.geojson',{'type':'FeatureCollection','features':[feature]})
        report={**imported,'built_at':datetime.now(timezone.utc).isoformat(),'region_id':code,'region_name':STATES[code],
                'category_specs':CATALOG,'family_specs':FAMILIES,'group_specs':GROUPS,'grid':{'crs':'EPSG:25832','step_m':1000,'valid_cells':int(mask.sum()),'width':xx.shape[1],'height':xx.shape[0]},
                'image_coordinates':[[west,north],[east,north],[east,south],[west,south]],'colors':COLORS,'visualization':VISUALIZATION,
                'breaks_minutes':BREAKS,'breaks_km':[v*4/60 for v in BREAKS],'categories':{},'registry':{'status':'not_integrated'},'merged_duplicates':imported.get('merged_duplicates',0),
                'limitations':['OSM-Bestand ist nicht vollständig und kein amtliches Versorgungsregister.','Klinik-Fachgebietsangaben sind stark lückenhaft; konkrete Operationen werden nicht belegt.','Entfernung misst keine Schulqualität, freien Plätze, Arzttermine oder Zugtakte.','Vereinfachtes Fußzugangsnetz; Zu- und Abwege sind als Luftlinien modelliert. Keine geprüfte Autofahrstrecke.','Grenzen zwischen Bundesländern schneiden die gemeinsame Netzberechnung nicht ab. Außerhalb des Deutschland-Extrakts sind Nachbarländer nicht vollständig berücksichtigt.','Schraffierte Flächen bedeuten fehlende Berechnung, nicht bestätigte Unterversorgung.']}
        report['verified_sites_in_region'] = [
            {'id': row['id'], 'name': row['name'], 'source_urls': row.get('verification_sources', {})}
            for row in contextual if row.get('region_id') == code and row.get('verification_url')
        ]
        report['access_model'] = {
            'origin_limit_m': MAX_ORIGIN_CONNECTOR_M,
            'destination_limit_m': MAX_TARGET_CONNECTOR_M,
            'additional_approach_limit_m': MAX_ALTERNATIVE_CONNECTOR_M,
        }
        regions[code]={'path':path,'mask':mask,'nearest':indices,'connector':start_distance,'ix':ix,'iy':iy,'inside':inside,'report':report,'contextual':contextual,'bbox':geometry.bounds}
        print(f'Raster vorbereitet: {STATES[code]} ({mask.sum():,} Zellen)',flush=True)
    del access
    gc.collect()
    seeds={};field_index=json.loads((DATA/'fields.json').read_text(encoding='utf-8')) if (DATA/'fields.json').exists() else {}
    previous_seeds = json.loads((DATA/'route_seeds.json').read_text(encoding='utf-8')) if args.reuse_fields and (DATA/'route_seeds.json').exists() else {}
    if args.prepared_fields is not None:
        prepared = json.loads(args.prepared_fields.read_text(encoding='utf-8'))
        if prepared['graph_mtime'] != (DATA/'walking_graph.npz').stat().st_mtime:
            raise ValueError('Vorberechnete Felder gehören zu einem anderen Wegenetz.')
        field_index.update(prepared['fields'])
        previous_seeds.update(prepared['seeds'])
    field_output=DATA/'fields'/RUN;field_output.mkdir(parents=True,exist_ok=True)
    for category,selected,targets,distance,pred,cached in category_fields(
        graph, sites, field_index.copy(), previous_seeds, args.reuse_fields, args.workers
    ):
        if not cached:
            np.save(field_output/f'{category}.distance.npy',distance.astype(np.float32));np.save(field_output/f'{category}.pred.npy',pred.astype(np.int32))
            field_index[category]={'distance':f'fields/{RUN}/{category}.distance.npy','pred':f'fields/{RUN}/{category}.pred.npy'}
        seeds[category]=target_seeds(selected)
        for code,region in regions.items():
            values=route_costs(distance, region['nearest'], region['connector']).min(axis=-1)
            finite=np.isfinite(values)&region['mask'];sampled=values[region['iy'],region['ix']]
            Image.fromarray(colorize(sampled,region['inside'])).save(region['path']/f'heat-{category}.png')
            Image.fromarray(numeric_png(sampled,region['inside'])).save(region['path']/f'values-{category}.png')
            np.save(DATA/f'{code}.{category}.grid.npy',values.astype(np.float32))
            own=sum(row.get('region_id')==code for row in selected);context=sum(category in row['categories'] for row in region['contextual'])
            routable=sum(row['routable'] for row in selected)
            region['report']['categories'][category]={'in_region':own,'total':len(selected),'outside':context-own,'routable':routable,'access_seed_nodes':len(targets),'unconnected':len(selected)-routable,'computed_cells':int(finite.sum()),'missing_cells':int((region['mask']&~finite).sum())}
        del distance,pred
        gc.collect()
        print(f'Exportiert: {category} für 16 Bundesländer',flush=True)
    save_json(DATA/'facilities.json',sites)
    save_json(DATA/'route_seeds.json',seeds)
    save_json(DATA/'fields.json',field_index)
    for source in ['roads','water']:
        features=json.loads((DATA/f'{source}.geojson').read_text(encoding='utf-8'))['features']
        bounds=np.array([shape(row['geometry']).bounds for row in features])
        for code,region in regions.items():
            west,south,east,north=region['bbox']
            chosen=np.flatnonzero((bounds[:,0]<=east+.03)&(bounds[:,2]>=west-.03)&(bounds[:,1]<=north+.03)&(bounds[:,3]>=south-.03))
            save_json(region['path']/f'{source}.geojson',{'type':'FeatureCollection','features':[features[i] for i in chosen]})
        del features,bounds
        gc.collect()
    for region in regions.values():save_json(region['path']/'report.json',region['report'])
    energy_path=DATA/'energy.geojson'
    if energy_path.exists():
        energy=json.loads(energy_path.read_text(encoding='utf-8'))['features']
        energy_bounds=np.array([shape(row['geometry']).bounds for row in energy])
        for region in regions.values():
            west,south,east,north=region['bbox']
            chosen=np.flatnonzero((energy_bounds[:,0]<=east+.03)&(energy_bounds[:,2]>=west-.03)&(energy_bounds[:,1]<=north+.03)&(energy_bounds[:,3]>=south-.03)) if len(energy) else []
            save_json(region['path']/'energy.geojson',{'type':'FeatureCollection','features':[energy[i] for i in chosen]})
    overview={'type':'FeatureCollection','features':[]}
    manifest={'title':'Deutschland Atlas','data_stand':imported.get('osm_timestamp'),'source_url':imported['source_url'],'regions':[]}
    previous_manifest=WEB/'germany.json'
    previous_regions={}
    if previous_manifest.exists():
        previous=json.loads(previous_manifest.read_text(encoding='utf-8'))
        if previous.get('population',{}).get('ready'):manifest['population']=previous['population']
        previous_regions={row['id']:row for row in previous['regions']}
    for feature in countries['features']:
        code=feature['properties']['id'];overview['features'].append({**feature,'geometry':mapping(shapes[code].simplify(.003,preserve_topology=True))})
        manifest['regions'].append({'id':code,'name':STATES[code],'ready':True,'root':f'data/regions/{RUN}/{code}/','bounds':list(shapes[code].bounds),'label':feature['properties']['label']})
        district_path = f'data/districts/{code}.json'
        if (ROOT / 'web' / district_path).is_file():
            manifest['regions'][-1]['districts'] = district_path
        district_index=previous_regions.get(code,{}).get('districtIndex')
        if district_index and (ROOT/'web'/district_index).is_file():
            manifest['regions'][-1]['districtIndex']=district_index
    save_json(WEB/'germany.geojson',overview);save_json(WEB/('germany.pending.json' if args.defer_manifest else 'germany.json'),manifest)
    print(json.dumps({'status':'complete','states':len(regions),'categories':len(CATALOG),'seconds':round(time.perf_counter()-started,1)},ensure_ascii=False),flush=True)

if __name__=='__main__':main()
