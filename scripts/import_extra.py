"""Read only requested extra sites and energy surroundings; keep existing network."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'));sys.path.insert(0,str(ROOT))
import json,time
import osmium
from shapely.geometry import shape,mapping
from pyproj import Transformer
from scripts.import_osm import Importer,save_json
from scripts.domain import deduplicate
from scripts.build_germany import clean_rows

EXTRA={'bathing','swimming_pool','theatre','bowling','diy','car_dealer','car_repair','fuel','charging'}

def main():
    started=time.perf_counter();handler=Importer();energy=[]
    wanted=osmium.filter.TagFilter(*[('leisure',v) for v in ['bathing_place','beach_resort','swimming_pool','sports_centre','water_park','bowling_alley']],
        ('natural','beach'),('amenity','theatre'),('amenity','fuel'),('amenity','charging_station'),
        ('sport','10pin'),('sport','9pin'),*[('shop',v) for v in ['doityourself','car','car_repair']],('power','plant'))
    processor=osmium.FileProcessor(str(ROOT/'data/raw/germany/germany.osm.pbf')).with_locations().with_areas().with_filter(wanted)
    print('Import: Freizeit, Auto und Energieanlagen',flush=True)
    for obj in processor:
        if isinstance(obj,osmium.osm.Node):
            if not obj.location.valid():continue
            lon,lat=obj.location.lon,obj.location.lat;source=f'node/{obj.id}';geometry={'type':'Point','coordinates':[lon,lat]}
        elif isinstance(obj,osmium.osm.Area):
            try:geom=shape(json.loads(handler.factory.create_multipolygon(obj)))
            except (RuntimeError,ValueError):continue
            point=geom.representative_point();lon,lat=point.x,point.y;source=f"{'way' if obj.from_way() else 'relation'}/{obj.orig_id()}";geometry=mapping(geom.simplify(.00005,preserve_topology=True))
        else:continue
        tags=dict(obj.tags)
        handler.poi(tags,lon,lat,source)
        if tags.get('power')=='plant' and not any(tags.get(k)=='yes' for k in ['disused','abandoned','demolished']):
            for kind in {'wind','solar'}&set(tags.get('plant:source','').split(';')):
                energy.append({'type':'Feature','properties':{'id':source,'name':tags.get('name',''),'kind':kind},'geometry':geometry})
    sites=[{**row,'categories':[key for key in row['categories'] if key in EXTRA]} for row in handler.pois if EXTRA.intersection(row['categories'])]
    from scripts.source_guard import load_guard
    guard = load_guard()
    changed,findings=clean_rows(sites,guard);edits,issues=clean_rows([row['properties'] for row in energy],guard)
    data=ROOT/'data/processed/germany';save_json(data/'extra-input-check.json',{'changed_fields':changed+edits,'findings':findings+issues})
    if findings or issues:raise RuntimeError('Quellbefunde vor Verarbeitung prüfen: extra-input-check.json')
    project=Transformer.from_crs(4326,25832,always_xy=True)
    for row in sites:row['x'],row['y']=project.transform(row['lon'],row['lat'])
    sites=deduplicate(sites)
    save_json(data/'extra-facilities.json',sites);save_json(data/'energy.geojson',{'type':'FeatureCollection','features':energy})
    print(json.dumps({'sites':len(sites),'categories':{key:sum(key in row['categories'] for row in sites) for key in sorted(EXTRA)},'energy_features':len(energy),'seconds':round(time.perf_counter()-started,1)},ensure_ascii=False),flush=True)

if __name__=='__main__':main()
