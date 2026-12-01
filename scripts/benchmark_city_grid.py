"""Measure 100-m sampling in Berlin without changing the published map."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'));sys.path.insert(0,str(ROOT))
import json,time
import numpy as np
from shapely import transform,contains_xy
from scripts.country_routes import CountryRoutes

def main():
    start=time.perf_counter();routes=CountryRoutes();nodes,tree=routes.tree('DE-BE');index_seconds=time.perf_counter()-start
    geometry=transform(routes.shapes['DE-BE'],routes.project.transform,interleaved=False)
    field,_=routes.fields('gp');results=[]
    for step in [1000,100]:
        west,south,east,north=geometry.bounds
        xx,yy=np.meshgrid(np.arange(np.floor(west/step)*step+step/2,np.ceil(east/step)*step,step),np.arange(np.ceil(north/step)*step-step/2,np.floor(south/step)*step,-step))
        mask=contains_xy(geometry,xx,yy);coords=np.c_[xx[mask],yy[mask]];times=[]
        for _ in range(3):
            began=time.perf_counter();connectors,nearest=tree.query(coords);values=field[nodes[nearest]]+connectors/(4000/60);known=np.isfinite(values)&(connectors<=700);times.append(time.perf_counter()-began)
        results.append({'step_m':step,'cells':len(coords),'known_cells':int(known.sum()),'median_sampling_seconds':round(float(np.median(times)),3),'raw_metres_plus_status_bytes':len(coords)*5})
    report={'region':'Berlin','index_initialization_seconds':round(index_seconds,2),'category':'gp','results':results,'note':'Lokale Messung, vorhandene Netz- und Entfernungsfelder. Kein Nachweis zusätzlicher Quellengenauigkeit.'}
    (ROOT/'docs/100M-RASTER-BENCHMARK.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
