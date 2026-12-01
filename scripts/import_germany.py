"""Bundesweiter gefilterter Import. Originalnetz bleibt bis zum Erfolg erhalten."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'))
sys.path.insert(0,str(ROOT))
import gc,json,time
from datetime import datetime,timezone
import numpy as np
import osmium
from pyproj import Transformer
from scipy.sparse import save_npz
from shapely.geometry import shape,mapping
from scripts.import_osm import Importer,save_json
from scripts.import_places import place_record
from scripts.domain import deduplicate,graph_from_arrays
from scripts.regions import STATES

OUT=ROOT/'data/processed/germany'
OUT.mkdir(parents=True,exist_ok=True)

class GermanyImporter(Importer):
    def __init__(self):
        super().__init__()
        self.state_features={}

    def node(self,node):
        if not node.location.valid(): return
        tags=dict(node.tags)
        if tags.get('foot') in {'no','private'} or (tags.get('access') in {'no','private'} and tags.get('foot') not in {'yes','designated','permissive'}):
            self.blocked.add(node.id)
        self.poi(tags,node.location.lon,node.location.lat,f'node/{node.id}')
        if tags.get('place'):
            row=place_record(node)
            if row:self.places.append(row)

    def area(self,area):
        super().area(area)
        tags=dict(area.tags)
        code=tags.get('ISO3166-2','')
        if tags.get('boundary')!='administrative' or tags.get('admin_level')!='4' or code not in STATES:return
        try:
            geom=shape(json.loads(self.factory.create_multipolygon(area)))
            p=geom.representative_point()
            self.state_features[code]={'type':'Feature','properties':{'id':code,'name':STATES[code],'label':[p.x,p.y]},'geometry':mapping(geom.simplify(.00015,preserve_topology=True))}
        except (RuntimeError,ValueError):pass

def main():
    started=time.perf_counter()
    pbf=ROOT/'data/raw/germany/germany.osm.pbf'
    handler=GermanyImporter()
    processor=osmium.FileProcessor(str(pbf)).with_locations().with_areas().with_filter(osmium.filter.KeyFilter('highway','waterway','natural','place','amenity','shop','healthcare','railway','leisure','sport','boundary','access','foot'))
    print('Deutschland: gefilterter Import gestartet',flush=True)
    count=0; last=time.perf_counter()
    for obj in processor:
        if isinstance(obj,osmium.osm.Node):handler.node(obj)
        elif isinstance(obj,osmium.osm.Way):handler.way(obj)
        elif isinstance(obj,osmium.osm.Area):handler.area(obj)
        count+=1
        if count%100000==0 and time.perf_counter()-last>25:
            print(json.dumps({'objects':count,'network_nodes':len(handler.lon),'edges':len(handler.u),'sites':len(handler.pois),'states':len(handler.state_features),'seconds':round(time.perf_counter()-started)}),flush=True)
            last=time.perf_counter()
    del processor
    gc.collect()
    if set(handler.state_features)!=set(STATES):
        raise RuntimeError(f'Landesgrenzen unvollständig: {sorted(set(STATES)-set(handler.state_features))}')
    save_json(OUT/'states.geojson',{'type':'FeatureCollection','features':list(handler.state_features.values())})
    save_json(OUT/'places.json',handler.places)
    for name,features in [('roads',handler.roads),('water',handler.water)]:save_json(OUT/f'{name}.geojson',{'type':'FeatureCollection','features':features})
    project=Transformer.from_crs(4326,25832,always_xy=True)
    for row in handler.pois:row['x'],row['y']=project.transform(row['lon'],row['lat'])
    facilities=deduplicate(handler.pois)
    save_json(OUT/'facilities.json',facilities)
    handler.pois.clear(); handler.places.clear(); handler.roads.clear(); handler.water.clear(); handler.index.clear();handler.blocked.clear()
    gc.collect()
    print('Deutschland: Geometrien gespeichert; Netzmatrix wird aufgebaut',flush=True)
    lon,lat=np.frombuffer(handler.lon,dtype=np.float64),np.frombuffer(handler.lat,dtype=np.float64)
    x,y=project.transform(lon,lat)
    for name,values in [('lon',lon),('lat',lat),('x',x),('y',y)]:np.save(OUT/f'{name}.npy',values)
    u,v=np.frombuffer(handler.u,dtype=np.uint32).view(np.int32),np.frombuffer(handler.v,dtype=np.uint32).view(np.int32)
    costs=np.empty(len(u),dtype=np.float64)
    for begin in range(0,len(u),3000000):
        end=min(begin+3000000,len(u));a,b=u[begin:end],v[begin:end]
        costs[begin:end]=np.hypot(x[a]-x[b],y[a]-y[b])/(4000/60)
    valid=costs>.00015
    graph=graph_from_arrays(len(lon),u[valid],v[valid],costs[valid])
    print(f'Deutschland: Matrix {graph.shape[0]:,} Knoten, {graph.nnz:,} Kanten',flush=True)
    save_npz(OUT/'walking_graph.npz',graph)
    reader=osmium.io.Reader(str(pbf));timestamp=reader.header().get('osmosis_replication_timestamp');reader.close()
    report={'retrieved_at':datetime.now(timezone.utc).isoformat(),'osm_timestamp':timestamp,'source_url':'https://download.geofabrik.de/europe/germany.html','license':'ODbL 1.0','pbf_bytes':pbf.stat().st_size,'network_nodes':len(lon),'directed_edges':int(graph.nnz),'deduplicated_sites':len(facilities),'crs':'EPSG:25832','import_seconds':round(time.perf_counter()-started,1)}
    save_json(OUT/'import_report.json',report)
    print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
