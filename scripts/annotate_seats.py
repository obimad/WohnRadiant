"""Use explicit OSM admin-centre membership and capital tags for overview labels."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'));sys.path.insert(0,str(ROOT))
import json,osmium
from scripts.import_osm import save_json

def main():
    seats=set()
    for obj in osmium.FileProcessor(str(ROOT/'data/raw/germany/germany.osm.pbf')).with_filter(osmium.filter.KeyFilter('capital','admin_level')):
        tags=dict(obj.tags)
        if isinstance(obj,osmium.osm.Node) and set(tags.get('capital','').split(';'))&{'yes','2','4','6'}:seats.add(f'node/{obj.id}')
        elif isinstance(obj,osmium.osm.Relation) and tags.get('boundary')=='administrative' and tags.get('admin_level') in {'4','6'}:
            for member in obj.members:
                if member.role in {'admin_centre','label'} and member.type=='n':seats.add(f'node/{member.ref}')
    data=ROOT/'data/processed/germany';save_json(data/'seat_ids.json',sorted(seats))
    manifest=json.loads((ROOT/'web/data/germany.json').read_text(encoding='utf-8'));counts={}
    files=[data/'places.json',ROOT/'web/data/places.json',*[ROOT/'web'/region['root']/'places.json' for region in manifest['regions']]]
    for file in files:
        rows=json.loads(file.read_text(encoding='utf-8'))
        for row in rows:row['seat']=row.get('id') in seats
        save_json(file,rows);counts[str(file.relative_to(ROOT))]=sum(row['seat'] for row in rows)
    save_json(ROOT/'docs/seat-label-check.json',{'status':'complete','source':'OSM capital=yes/2/4/6 and admin_level=4/6 admin_centre or settlement label','counts':counts})
    print(json.dumps({'status':'complete','seat_ids':len(seats),'package_counts':counts},ensure_ascii=False),flush=True)

if __name__=='__main__':main()
