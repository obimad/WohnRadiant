"""Stellt die Bundeslandauswahl schon vor Abschluss der großen Berechnung bereit."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'));sys.path.insert(0,str(ROOT))
from shapely.geometry import shape,mapping
from scripts.import_osm import save_json
from scripts.regions import STATES

existing=ROOT/'web/data/germany.json'
if existing.exists():
    published=json.loads(existing.read_text(encoding='utf-8')).get('regions',[])
    if len(published)==16 and all(row.get('ready') for row in published):
        raise SystemExit('Vollständiger Deutschland-Datenstand bleibt erhalten; Entwurf nicht geschrieben.')

source=json.loads((ROOT/'data/processed/germany/states.geojson').read_text(encoding='utf-8'))
overview={'type':'FeatureCollection','features':[]};regions=[]
for row in source['features']:
    code=row['properties']['id'];geometry=shape(row['geometry'])
    overview['features'].append({**row,'geometry':mapping(geometry.simplify(.003,preserve_topology=True))})
    regions.append({'id':code,'name':STATES[code],'ready':code=='DE-BB','root':'data/' if code=='DE-BB' else '', 'bounds':list(geometry.bounds),'label':row['properties']['label']})
save_json(ROOT/'web/data/germany.geojson',overview)
save_json(ROOT/'web/data/germany.json',{'title':'Deutschland Atlas','status':'national_calculation_running','regions':regions})
print('Deutschlandübersicht mit 16 Bundesländern vorbereitet')
