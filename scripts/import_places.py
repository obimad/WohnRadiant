"""Importiert Ortsnamen auch für Ortsteile und kleine Siedlungen."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'))
sys.path.insert(0,str(ROOT))
import argparse,json
import osmium
from scripts.regions import PLACE_KINDS
from scripts.import_osm import save_json

def place_record(node):
    tags=dict(node.tags)
    kind=tags.get('place','')
    if kind not in PLACE_KINDS or not tags.get('name') or not node.location.valid(): return None
    population=tags.get('population','').replace(' ','').replace('.','')
    return {'id':f'node/{node.id}','name':tags['name'],'kind':kind,'lon':node.location.lon,'lat':node.location.lat,
            'postcode':tags.get('postal_code',tags.get('addr:postcode','')),'population':int(population) if population.isdigit() else 0,
            'seat':bool(set(tags.get('capital','').split(';'))&{'yes','2','4','6'})}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--pbf',default=str(ROOT/'data/raw/brandenburg.osm.pbf'))
    parser.add_argument('--output',default=str(ROOT/'web/data/places.json'))
    args=parser.parse_args()
    rows=[]
    for obj in osmium.FileProcessor(args.pbf).with_filter(osmium.filter.KeyFilter('place')):
        if isinstance(obj,osmium.osm.Node):
            row=place_record(obj)
            if row: rows.append(row)
    if len(rows)<100: raise RuntimeError('Unvollständiger Ortsimport')
    save_json(Path(args.output),rows)
    print(json.dumps({'places':len(rows),'kinds':sorted({r['kind'] for r in rows})}))

if __name__=='__main__': main()
