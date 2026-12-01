"""Give facilities an approach node in each nearby network component.

A courtyard with no public-network connection must not hide a hospital 35 m
from an accessible street. Connectors remain explicit straight-line estimates.
"""
import sys,json,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'));sys.path.insert(0,str(ROOT))
import numpy as np
from scipy.spatial import cKDTree
from scripts.import_osm import save_json
from scripts.catalog import CATALOG

def component_approaches(nodes,distances,labels):
    order=np.argsort(distances)
    _,first=np.unique(labels[nodes[order]],return_index=True)
    return [[int(nodes[index]),round(float(distances[index]),1)] for index in order[first]]

def main():
    start=time.perf_counter();data=ROOT/'data/processed/germany'
    labels=np.load(data/'components.npy',mmap_mode='r');active=np.load(data/'active.npy',mmap_mode='r')
    x=np.load(data/'x.npy',mmap_mode='r');y=np.load(data/'y.npy',mmap_mode='r')
    print('Building approach index',flush=True);tree=cKDTree(np.c_[x[active],y[active]])
    rows=json.loads((data/'facilities.json').read_text(encoding='utf-8'));extra=0;count=0
    for row in rows:
        if not any(key in CATALOG for key in row['categories']):continue
        nearby=active[tree.query_ball_point([row['x'],row['y']],500)]
        if len(nearby):
            distances=np.hypot(x[nearby]-row['x'],y[nearby]-row['y'])
            row['access_nodes']=component_approaches(nearby,distances,labels)
        else:row['access_nodes']=[]
        extra+=max(0,len(row['access_nodes'])-1);count+=1
        if count%50000==0:print(f'Approaches: {count} facilities / {round(time.perf_counter()-start)} s',flush=True)
    save_json(data/'facilities.before-attachments.json',json.loads((data/'facilities.json').read_text(encoding='utf-8')))
    save_json(data/'facilities.json',rows)
    report={'facilities':count,'additional_component_approaches':extra,'max_connector_m':500,'graph_mtime':(data/'walking_graph.npz').stat().st_mtime,'seconds':round(time.perf_counter()-start)}
    save_json(ROOT/'docs/attachment-check.json',report);print(json.dumps(report),flush=True)

if __name__=='__main__':main()
