"""Publish checked energy geometry independently of route calculations."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'));sys.path.insert(0,str(ROOT))
import json
from datetime import datetime,timezone
from collections import Counter
import numpy as np
from shapely.geometry import shape,mapping
from scripts.import_osm import save_json

def main():
    web=ROOT/'web';manifest=json.loads((web/'data/germany.json').read_text(encoding='utf-8'))
    data=json.loads((ROOT/'data/processed/germany/energy.geojson').read_text(encoding='utf-8'));features=data['features']
    bounds=np.array([shape(row['geometry']).bounds for row in features]);stamp=datetime.now(timezone.utc).isoformat()
    def publish(directory,rows):
        save_json(directory/'energy.geojson',{'type':'FeatureCollection','features':rows})
        report=json.loads((directory/'report.json').read_text(encoding='utf-8'))
        report['energy_counts']=dict(Counter(f"{row['properties']['kind']}_{row['properties']['source_type']}" for row in rows));report['energy_updated_at']=stamp
        save_json(directory/'report.json',report)
    for region in manifest['regions']:
        west,south,east,north=region['bounds']
        chosen=np.flatnonzero((bounds[:,0]<=east+.03)&(bounds[:,2]>=west-.03)&(bounds[:,1]<=north+.03)&(bounds[:,3]>=south-.03))
        publish(web/region['root'],[features[i] for i in chosen])
    overview=[{**row,'geometry':mapping(shape(row['geometry']).simplify(.0005,preserve_topology=True))} for row in features]
    publish(web/manifest['overview']['root'],overview)
    print(json.dumps({'status':'complete','packages':17,'counts':dict(Counter(f"{row['properties']['kind']}_{row['properties']['source_type']}" for row in features))}),flush=True)

if __name__=='__main__':main()
