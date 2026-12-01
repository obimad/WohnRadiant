"""Regionale Punktabfragen auf dem gemeinsamen Deutschland-Netz, lazy geladen."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'))
sys.path.insert(0,str(ROOT))
import json,math,threading
from functools import lru_cache
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import shape,Point,LineString
from pyproj import Transformer
from scripts.regions import STATES
from scripts.catalog import CATALOG
from scripts.network_access import MAX_ORIGIN_CONNECTOR_M, METRES_PER_MINUTE, NetworkAccess, load_components, route_costs

class CountryRoutes:
    def __init__(self):
        self.root=ROOT/'data/processed/germany'
        features=json.loads((self.root/'states.geojson').read_text(encoding='utf-8'))['features']
        self.shapes={row['properties']['id']:shape(row['geometry']) for row in features}
        self.lon=np.load(self.root/'lon.npy',mmap_mode='r');self.lat=np.load(self.root/'lat.npy',mmap_mode='r')
        self.x=np.load(self.root/'x.npy',mmap_mode='r');self.y=np.load(self.root/'y.npy',mmap_mode='r');self.active=np.load(self.root/'active.npy',mmap_mode='r')
        self.seeds=json.loads((self.root/'route_seeds.json').read_text(encoding='utf-8'))
        self.facilities={row['id']:row for row in json.loads((self.root/'facilities.json').read_text(encoding='utf-8'))}
        self.field_index=json.loads((self.root/'fields.json').read_text(encoding='utf-8')) if (self.root/'fields.json').exists() else {}
        self.component_labels, self.main_component = load_components(self.root)
        self.project=Transformer.from_crs(4326,25832,always_xy=True)
        self.lock=threading.RLock()

    @lru_cache(maxsize=2)
    def tree(self,code):
        west,south,east,north=self.shapes[code].bounds
        parts=[]
        for begin in range(0,len(self.active),3000000):
            indices=self.active[begin:begin+3000000];lon=self.lon[indices];lat=self.lat[indices]
            mask=(lon>=west-.02)&(lon<=east+.02)&(lat>=south-.02)&(lat<=north+.02)
            if mask.any():parts.append(indices[mask])
        nodes=np.concatenate(parts)
        return nodes,cKDTree(np.c_[self.x[nodes],self.y[nodes]])

    @lru_cache(maxsize=3)
    def fields(self,category):
        distance,pred=self.field_paths(category)
        return np.load(distance,mmap_mode='r'),np.load(pred,mmap_mode='r')

    def field_paths(self,category):
        entry=getattr(self,'field_index',{}).get(category,{})
        return self.root/entry.get('distance',f'{category}.distance.npy'),self.root/entry.get('pred',f'{category}.pred.npy')

    @lru_cache(maxsize=2)
    def access_index(self, region):
        nodes, tree = self.tree(region)
        return NetworkAccess(self.x, self.y, nodes, self.component_labels, self.main_component, tree=tree)

    def access_candidates(self, region, points):
        with self.lock:
            access = self.access_index(region)
        return access.candidates(points, MAX_ORIGIN_CONNECTOR_M)

    def query(self,lon,lat,category,region):
        if region not in STATES or category not in CATALOG or not math.isfinite(lon) or not math.isfinite(lat):raise ValueError('Ungültige Region, Kategorie oder Koordinaten.')
        if not self.shapes[region].covers(Point(lon,lat)):raise ValueError('Bitte einen Punkt im gewählten Bundesland auswählen.')
        if not self.seeds[category]:return {'status':'unavailable','message':'Für diese Kategorie sind keine ausreichend belegten Ziele erfasst.'}
        nodes, connectors = self.access_candidates(region, np.asarray([self.project.transform(lon, lat)]))
        distance,pred=self.fields(category)
        costs = route_costs(distance, nodes[0], connectors[0])
        index = int(costs.argmin())
        minutes = float(costs[index])
        if not math.isfinite(minutes):return {'status':'unavailable','message':'Keine Modellverbindung berechenbar. Das belegt kein Fehlen des Angebots.'}
        node = int(nodes[0, index])
        connector = float(connectors[0, index])
        sequence=[];current=node
        for _ in range(200000):
            sequence.append(current);following=int(pred[current])
            if following==len(self.lon):break
            if following<0 or following>=len(self.lon):return {'status':'unavailable','message':'Keine vollständige Verbindung im Modell.'}
            current=following
        else:return {'status':'unavailable','message':'Die Verbindung überschreitet die Modellgrenze.'}
        target=self.seeds[category].get(str(sequence[-1]))
        if not target:return {'status':'unavailable','message':'Zielzuordnung nicht verfügbar.'}
        site=self.facilities[target['id']]
        coordinates=[[lon,lat]]+[[float(self.lon[n]),float(self.lat[n])] for n in sequence]+[[site['lon'],site['lat']]]
        geometry=LineString(coordinates).simplify(.00003)
        metres = minutes * METRES_PER_MINUTE
        facility = {key: site.get(key) for key in ['id','name','city','street','region','lon','lat','source']}
        facility['verification_url'] = site.get('verification_sources', {}).get(category, site.get('verification_url'))
        return {'status':'ok','region':region,'minutes':round(minutes,1),'km':round(metres/1000,2),'meters':round(metres),
                'connector_m':round(connector),'destination_connector_m':target['connector_m'],
                'facility':facility,'geometry':{'type':'LineString','coordinates':list(geometry.coords)}}
