"""Precompute bounded 100-m numeric map tiles for ordinary static webspace."""
import sys,math,json,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'));sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image
from shapely.geometry import box
from scripts.country_routes import CountryRoutes
from scripts.detail_grid import DetailGrid
from scripts.heatmap import numeric_png
from scripts.catalog import CATALOG
from scripts.regions import STATES
from scripts.import_osm import save_json
from scripts.network_access import route_costs


def export_tile(job, region, output, detail, fields, field_stamps):
    ix, iy = job
    bounds = (ix/4, iy/4, (ix+1)/4, (iy+1)/4)
    key = f'{ix}-{iy}'
    folder = output / key
    marker = folder / 'tile.json'
    needed = [
        category for category in CATALOG
        if not (folder/f'{category}.png').is_file()
        or (folder/f'{category}.png').stat().st_mtime < field_stamps[category]
    ]
    if marker.is_file() and not needed:
        return json.loads(marker.read_text(encoding='utf-8'))
    grid = detail.sample(region, bounds)
    if not grid['inside'].any():
        return None
    folder.mkdir(parents=True, exist_ok=True)
    for category in needed:
        values = route_costs(fields[category], grid['nodes'], grid['connectors']).min(axis=-1)
        pixels = numeric_png(values[grid['iy'], grid['ix']], grid['inside'])
        destination = folder / f'{category}.png'
        staged = destination.with_suffix('.png.tmp')
        Image.fromarray(pixels).save(staged, format='PNG', compress_level=4)
        staged.replace(destination)
    entry = {
        'id': key, 'coordinates': grid['coordinates'],
        'width': grid['width'], 'height': grid['height'], 'cells': grid['cells'],
    }
    save_json(marker, entry)
    return entry


def main():
    started=time.perf_counter();routes=CountryRoutes();detail=DetailGrid(routes)
    base=ROOT/'web/data/detail-100m';summary=[]
    model_stamp = max((ROOT/'scripts'/name).stat().st_mtime for name in ('network_access.py','detail_grid.py'))
    paths = {category: routes.field_paths(category)[0] for category in CATALOG}
    fields = {category: np.load(path, mmap_mode='r') for category, path in paths.items()}
    field_stamps = {category: max(model_stamp, path.stat().st_mtime) for category, path in paths.items()}
    for region in ['DE-BE','DE-BB',*[code for code in STATES if code not in {'DE-BE','DE-BB'}]]:
        shape=routes.shapes[region];west,south,east,north=shape.bounds;tiles=[]
        output=base/region;output.mkdir(parents=True,exist_ok=True)
        print(f'{region}: begin',flush=True)
        jobs = [
            (ix, iy)
            for iy in range(math.floor(south*4),math.ceil(north*4))
            for ix in range(math.floor(west*4),math.ceil(east*4))
            if shape.intersects(box(ix/4, iy/4, (ix+1)/4, (iy+1)/4))
        ]
        with ThreadPoolExecutor(max_workers=4) as executor:
            results = executor.map(
                lambda job: export_tile(job, region, output, detail, fields, field_stamps),
                jobs,
            )
            tiles = [entry for entry in results if entry is not None]
        save_json(output/'index.json',{'region':region,'step_m':100,'bounds':[west,south,east,north],'categories':list(CATALOG),'tiles':tiles})
        summary.append({'region':region,'tiles':len(tiles)});save_json(ROOT/'docs/static-grid-build.json',{'status':'building','regions':summary,'elapsed_seconds':round(time.perf_counter()-started)})
        print(f'{region}: {len(tiles)} tiles / {round(time.perf_counter()-started)} s total',flush=True)
    save_json(ROOT/'docs/static-grid-build.json',{'status':'complete','regions':summary,'categories':len(CATALOG),'elapsed_seconds':round(time.perf_counter()-started)})
    print('All static 100-m tiles complete',flush=True)

if __name__=='__main__':main()
