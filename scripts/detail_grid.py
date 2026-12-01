"""Bounded, equal-spaced 100-m origins for the visible regional map window."""
import io,base64,math
import numpy as np
from PIL import Image
from functools import lru_cache
from shapely import contains_xy,transform
from shapely.geometry import box
from pyproj import Transformer
from scripts.heatmap import colorize,numeric_png
from scripts.catalog import CATALOG
from scripts.regions import STATES
from scripts.network_access import route_costs

STEP=100
MAX_CELLS=200000

def layout(bounds,project,max_cells=MAX_CELLS):
    if len(bounds)!=4 or not all(math.isfinite(value) for value in bounds):raise ValueError('Ungültiger Kartenausschnitt.')
    west,south,east,north=bounds
    if not (3<west<east<18 and 45<south<north<57):raise ValueError('Kartenausschnitt außerhalb Deutschlands.')
    xs,ys=project.transform([west,east,east,west],[south,south,north,north])
    minx=math.floor(min(xs)/STEP)*STEP;maxx=math.ceil(max(xs)/STEP)*STEP
    miny=math.floor(min(ys)/STEP)*STEP;maxy=math.ceil(max(ys)/STEP)*STEP
    width=(maxx-minx)//STEP;height=(maxy-miny)//STEP
    if width*height>max_cells or width<1 or height<1:raise ValueError('Für das 100-m-Raster bitte weiter hineinzoomen.')
    xx,yy=np.meshgrid(np.arange(minx+STEP/2,maxx,STEP),np.arange(maxy-STEP/2,miny,-STEP))
    return xx,yy,minx,maxy

def image_url(rgba):
    stream=io.BytesIO();Image.fromarray(rgba).save(stream,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(stream.getvalue()).decode('ascii')

class DetailGrid:
    def __init__(self,routes):
        self.routes=routes
        self.merc=Transformer.from_crs(4326,3857,always_xy=True)
        self.to_grid=Transformer.from_crs(3857,25832,always_xy=True)

    @lru_cache(maxsize=8)
    def sample(self,region,bounds):
        routes=self.routes;west,south,east,north=bounds
        rw,rs,re,rn=routes.shapes[region].bounds
        bounds=(max(west,rw),max(south,rs),min(east,re),min(north,rn))
        west,south,east,north=bounds
        if west>=east or south>=north:raise ValueError('Der Ausschnitt liegt außerhalb des gewählten Landes.')
        xx,yy,minx,maxy=layout(bounds,routes.project)
        nodes, connectors = routes.access_candidates(region, np.c_[xx.ravel(),yy.ravel()])
        nearest = nodes.reshape(*xx.shape, 2)
        connectors = connectors.reshape(*xx.shape, 2)
        mw,ms=self.merc.transform(west,south);me,mn=self.merc.transform(east,north)
        width=xx.shape[1];height=max(2,round(width*(mn-ms)/(me-mw)))
        if width*height>MAX_CELLS:raise ValueError('Für den Detailausschnitt bitte weiter hineinzoomen.')
        mx,my=np.meshgrid(np.linspace(mw+(me-mw)/(width*2),me-(me-mw)/(width*2),width),np.linspace(mn-(mn-ms)/(height*2),ms+(mn-ms)/(height*2),height))
        x,y=self.to_grid.transform(mx,my)
        ix=np.floor((x-minx)/STEP).astype(int);iy=np.floor((maxy-y)/STEP).astype(int)
        area=transform(routes.shapes[region],routes.project.transform,interleaved=False)
        inside=contains_xy(area,x,y)&(ix>=0)&(ix<xx.shape[1])&(iy>=0)&(iy<xx.shape[0])
        ix,iy=np.clip(ix,0,xx.shape[1]-1),np.clip(iy,0,xx.shape[0]-1)
        return {'nodes':nearest,'connectors':connectors,'ix':ix,'iy':iy,'inside':inside,'coordinates':[[west,north],[east,north],[east,south],[west,south]],'width':width,'height':height,'cells':xx.size}

    def query(self,region,bounds,categories,kind='heat'):
        if region not in STATES or not categories or len(categories)>len(CATALOG) or any(key not in CATALOG for key in categories) or kind not in {'heat','values'}:raise ValueError('Ungültige Detailraster-Anfrage.')
        if kind=='heat' and len(categories)!=1:raise ValueError('Einzelansicht benötigt genau eine Kategorie.')
        grid=self.sample(region,tuple(bounds));images={}
        for category in dict.fromkeys(categories):
            field,_=self.routes.fields(category)
            values = route_costs(field, grid['nodes'], grid['connectors']).min(axis=-1)
            sampled=values[grid['iy'],grid['ix']]
            images[category]=image_url(numeric_png(sampled,grid['inside']) if kind=='values' else colorize(sampled,grid['inside']))
        return {'status':'ok','region':region,'step_m':STEP,'width':grid['width'],'height':grid['height'],'cells':grid['cells'],'coordinates':grid['coordinates'],'images':images}
