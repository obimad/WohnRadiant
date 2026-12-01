"""Incremental POI import: preserve the existing network and every other category."""
import sys,json,time,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'));sys.path.insert(0,str(ROOT))
import osmium
from shapely.geometry import shape
from pyproj import Transformer
from scripts.import_osm import Importer,save_json
from scripts.domain import deduplicate,classify
from scripts.build_germany import clean_rows

def main():
    started=time.perf_counter();handler=Importer();kinds={'restaurant','cafe','ice_cream','fast_food','pub','bar','biergarten','food_court'}
    reader=osmium.FileProcessor(str(ROOT/'data/raw/germany/germany.osm.pbf')).with_locations().with_areas().with_filter(osmium.filter.TagFilter(*[('amenity',kind) for kind in kinds],('shop','ice_cream')))
    print('Gastronomy nodes and areas: importing',flush=True)
    for obj in reader:
        if isinstance(obj,osmium.osm.Node) and obj.location.valid():handler.poi(dict(obj.tags),obj.location.lon,obj.location.lat,f'node/{obj.id}')
        elif isinstance(obj,osmium.osm.Area):handler.area(obj)
    data=ROOT/'data/processed/germany';save_json(data/'gastronomy.raw.json',handler.pois)
    old=json.loads((data/'facilities.json').read_text(encoding='utf-8'))
    food={'gastronomy',*kinds}
    for row in old:row['categories']=[key for key in row['categories'] if key not in food]
    old=[row for row in old if row['categories']]
    ids={source:row for row in old for source in row.get('source_ids',[row['id']])}
    project=Transformer.from_crs(4326,25832,always_xy=True);added=0
    for row in handler.pois:row['x'],row['y']=project.transform(row['lon'],row['lat'])
    for row in deduplicate(handler.pois):
        found=next((ids[source] for source in row['source_ids'] if source in ids),None)
        if found:
            found['categories']=sorted(set(found['categories'])|set(row['categories']));found['cuisine']=row.get('cuisine','')
            found['source_ids']=list(dict.fromkeys([*found.get('source_ids',[found['id']]),*row['source_ids']]))
        else:old.append(row);added+=1
    for row in old:
        if row['categories']==['specialized']:
            kinds=set(re.split('[;,]',row.get('specialty','')))
            if kinds&{'psychiatry','psychosomatic','child_psychiatry'}:row['categories']=classify({'amenity':'hospital','healthcare:speciality':row['specialty']})
    rows=old
    from scripts.source_guard import load_guard
    guard = load_guard()
    changed,findings=clean_rows(rows,guard);report={'added_before_merge':added,'total':len(rows),'changed':changed,'findings':findings,'seconds':round(time.perf_counter()-started)}
    save_json(data/'gastronomy-input-check.json',report)
    if findings:raise RuntimeError('Source findings need review')
    save_json(data/'facilities.before-gastronomy.json',json.loads((data/'facilities.json').read_text(encoding='utf-8')))
    save_json(data/'facilities.json',rows);print(json.dumps(report),flush=True)

if __name__=='__main__':main()
