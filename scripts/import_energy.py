"""Resolve OSM wind-park site relations and show remaining turbines explicitly."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'));sys.path.insert(0,str(ROOT))
import json,time
from collections import Counter
import osmium
from shapely.geometry import shape,mapping,MultiPoint
from scripts.build_germany import clean_rows
from scripts.import_osm import save_json

def main():
    start=time.perf_counter();factory=osmium.geom.GeoJSONFactory();plants={};generators={};relations=[]
    reader=osmium.FileProcessor(str(ROOT/'data/raw/germany/germany.osm.pbf')).with_locations().with_areas().with_filter(osmium.filter.TagFilter(('power','plant'),('generator:source','wind')))
    print('Windpark-Zuordnungen und einzelne Windräder werden eingelesen',flush=True)
    for obj in reader:
        tags=dict(obj.tags)
        if any(tags.get(k)=='yes' for k in ['disused','abandoned','demolished']):continue
        if isinstance(obj,osmium.osm.Relation):
            if tags.get('power')=='plant':relations.append((f'relation/{obj.id}',tags,[(m.type,m.ref) for m in obj.members]))
            continue
        if isinstance(obj,osmium.osm.Node):
            if not obj.location.valid():continue
            source=f'node/{obj.id}';geometry={'type':'Point','coordinates':[obj.location.lon,obj.location.lat]}
        elif isinstance(obj,osmium.osm.Area):
            try:geometry=mapping(shape(json.loads(factory.create_multipolygon(obj))).simplify(.00005,preserve_topology=True))
            except (RuntimeError,ValueError):continue
            source=f"{'way' if obj.from_way() else 'relation'}/{obj.orig_id()}"
        else:continue
        def feature(kind,source_type):return {'type':'Feature','properties':{'id':source,'name':tags.get('name',''),'kind':kind,'source_type':source_type},'geometry':geometry}
        if tags.get('power')=='plant':
            for kind in {'wind','solar'}&set(tags.get('plant:source','').split(';')):
                if kind=='solar' and tags.get('location') in {'roof','rooftop'}:continue
                plants[source]=feature(kind,'plant')
        elif tags.get('power')=='generator' and tags.get('generator:source')=='wind':generators[source]=feature('wind','generator')
    used=set()
    for source,tags,members in relations:
        if 'wind' not in tags.get('plant:source','').split(';'):continue
        keys=[f"{'node' if kind=='n' else 'way' if kind=='w' else 'relation'}/{ref}" for kind,ref in members]
        selected=[key for key in keys if key in generators]
        if not selected:continue
        if source not in plants:
            points=[shape(generators[key]['geometry']).representative_point() for key in selected]
            plants[source]={'type':'Feature','properties':{'id':source,'name':tags.get('name',''),'kind':'wind','source_type':'plant'},'geometry':mapping(MultiPoint(points))}
        used.update(selected)
    features=[*plants.values(),*[feature for key,feature in generators.items() if key not in used]]
    from scripts.source_guard import load_guard
    guard = load_guard()
    changed,findings=clean_rows([row['properties'] for row in features],guard)
    data=ROOT/'data/processed/germany';report={'changed_fields':changed,'findings':findings,'features':len(features),'counts':dict(Counter(f"{row['properties']['kind']}_{row['properties']['source_type']}" for row in features)),'resolved_wind_members':len(used),'seconds':round(time.perf_counter()-start,1)}
    save_json(data/'energy-input-check.json',report)
    if findings:raise RuntimeError('Energie-Quellbefunde prüfen.')
    save_json(data/'energy.geojson',{'type':'FeatureCollection','features':features})
    print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
