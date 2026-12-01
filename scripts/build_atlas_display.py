"""Prepare compressed map display data from the published state packages."""

import argparse
import gzip
import json
import math
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / 'web'
POINT_FIELDS = ('id', 'name', 'lon', 'lat', 'street', 'city', 'categories', 'routable', 'verification_url', 'cuisine')


def read(path):
    return json.loads(path.read_bytes())


def packed(path, value):
    data = json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    path.write_bytes(gzip.compress(data, compresslevel=5, mtime=0))


def collection(lines):
    return {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': {}, 'geometry': {'type': 'MultiLineString', 'coordinates': lines[i:i+500]}}
        for i in range(0, len(lines), 500)
    ]}


def road_data(region, output):
    tiles = defaultdict(list)
    overview = []
    for row in read(region/'roads.geojson')['features']:
        points = [[round(lon, 5), round(lat, 5)] for lon, lat in row['geometry']['coordinates']]
        xs, ys = zip(*points)
        west, south, east, north = min(xs), min(ys), max(xs), max(ys)
        for x in range(math.floor(west*4), math.floor(east*4)+1):
            for y in range(math.floor(south*4), math.floor(north*4)+1):
                tiles[f'{x}-{y}'].append(points)
        if row['properties']['class'] in {'motorway', 'trunk'} or (
            row['properties']['class']=='primary' and max(east-west, north-south) >= .02
        ):
            overview.append(points)
    (output/'roads').mkdir(exist_ok=True)
    for key, lines in tiles.items():
        packed(output/'roads'/f'{key}.bin', collection(lines))
    return collection(overview), sorted(tiles)


def build(entry):
    src = WEB/entry['root']
    dest = src/'display-v1'
    dest.mkdir(exist_ok=True)
    (dest/'points').mkdir(exist_ok=True)
    rows = read(src/'facilities.json')
    fast = {key: [] for key in read(src/'report.json')['category_specs']}
    for row in rows:
        marker = {key: row.get(key) for key in POINT_FIELDS}
        for key in row['categories']:
            if key in fast:
                fast[key].append(marker)
    for key, markers in fast.items():
        packed(dest/'points'/f'{key}.bin', markers)
    unclassified = sum('unclassified' in row['categories'] for row in rows)
    packed(dest/'places.bin', read(src/'places.json'))
    if entry.get('districts'):
        packed(dest/'districts.bin', read(WEB/entry['districts']))
    roads, tiles = road_data(src, dest)
    packed(dest/'base.bin', {'boundaries': read(src/'boundaries.geojson'), 'water': read(src/'water.geojson'),
                             'roads': roads, 'roadTiles': tiles, 'unclassified': unclassified})
    (dest/'.htaccess').write_text('<IfModule mod_headers.c>\nHeader set Cache-Control "public, max-age=604800"\n</IfModule>\n', encoding='utf-8')
    print(entry['id'], len(rows), len(tiles), (dest/'base.bin').stat().st_size, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', default='germany.json')
    args = parser.parse_args()
    path = WEB/'data'/args.manifest
    manifest = read(path)
    with ProcessPoolExecutor(max_workers=3) as executor:
        list(executor.map(build, manifest['regions']))
    for entry in manifest['regions']:
        entry['display'] = entry['root'] + 'display-v1/'
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(manifest, ensure_ascii=False, separators=(',', ':'))+'\n', encoding='utf-8')
    temporary.replace(path)


if __name__ == '__main__':
    main()
