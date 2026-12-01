"""Export district boundaries from a local OpenStreetMap extract."""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.vendor-python'))

import osmium
from shapely import contains_xy, prepare, set_precision
from shapely.geometry import box, mapping, shape
from shapely.ops import unary_union

STATE = 'DE-BB'
DISTRICT_IDS = {f'12{code:03d}' for code in (*range(51, 55), *range(60, 74))}
MAP_EXTENT = box(-16, 29, 36, 69)
DISTRICT_CATALOG = 'data/districts/katalog-20261201/'
STATE_BY_PREFIX = dict(zip((f'{n:02d}' for n in range(1, 17)), (
    'DE-SH', 'DE-HH', 'DE-NI', 'DE-HB', 'DE-NW', 'DE-HE', 'DE-RP', 'DE-BW',
    'DE-BY', 'DE-SL', 'DE-BE', 'DE-BB', 'DE-MV', 'DE-SN', 'DE-ST', 'DE-TH',
)))
EXPECTED = dict(zip(STATE_BY_PREFIX.values(), (15, 7, 45, 2, 53, 27, 36, 44, 96, 6, 12, 18, 8, 13, 14, 22)))
HAMBURG_BOROUGHS = {28936, 28964, 28971, 30223, 30243, 30352, 30353}
LABELS = {'DE-BE': 'Bezirk', 'DE-HH': 'Bezirk', 'DE-HB': 'Stadt'}


def build(extract):
    districts = {}
    factory = osmium.geom.GeoJSONFactory()
    areas = (osmium.FileProcessor(str(extract)).with_locations().with_areas()
             .with_filter(osmium.filter.EntityFilter(osmium.osm.AREA))
             .with_filter(osmium.filter.TagFilter(('admin_level', '6'))))
    for area in areas:
        district_id = area.tags.get('de:amtlicher_gemeindeschluessel', '')[:5]
        if area.from_way() or district_id not in DISTRICT_IDS or area.tags.get('boundary') != 'administrative':
            continue
        geometry = shape(json.loads(factory.create_multipolygon(area)))
        if not geometry.is_valid:
            raise ValueError(f'Ungültige Kreisgrenze: {district_id}')
        geometry = geometry.simplify(0.00015, preserve_topology=True)
        districts[district_id] = (area.tags.get('name:de') or area.tags['name'], geometry)

    if districts.keys() != DISTRICT_IDS:
        raise ValueError(f'Kreisgrenzen fehlen: {sorted(DISTRICT_IDS - districts.keys())}')
    joined = unary_union([geometry for _, geometry in districts.values()])
    overlap = sum(geometry.area for _, geometry in districts.values()) - joined.area
    if overlap / joined.area > 0.001:
        raise ValueError('Die Kreisgrenzen überschneiden sich erheblich.')

    return {
        'region': STATE,
        'source': 'OpenStreetMap, administrative Grenzen (admin_level=6)',
        'districts': [
            {'id': district_id, 'name': name, 'bounds': list(geometry.bounds),
             'border': mapping(geometry), 'outside': mapping(MAP_EXTENT.difference(geometry))}
            for district_id, (name, geometry) in sorted(districts.items())
        ],
    }


def district_ids(extract):
    selected = {}
    levels = osmium.filter.TagFilter(('admin_level', '6'), ('admin_level', '9'))
    for relation in osmium.FileProcessor(extract, entities=osmium.osm.RELATION).with_filter(levels):
        tags = relation.tags
        if tags.get('boundary') != 'administrative':
            continue
        code = (tags.get('de:amtlicher_gemeindeschluessel') or tags.get('de:regionalschluessel') or '')[:5]
        if relation.id in HAMBURG_BOROUGHS:
            selected[relation.id] = ('DE-HH', f'hh-{relation.id}')
        elif tags.get('admin_level') == '9' and code in {f'110{i:02d}' for i in range(1, 13)}:
            selected[relation.id] = ('DE-BE', code)
        elif tags.get('admin_level') == '6' and len(code) == 5 and code.isascii() and code.isdigit():
            state = STATE_BY_PREFIX.get(code[:2])
            if state and state not in {'DE-BE', 'DE-HH'}:
                selected[relation.id] = (state, code)
    return selected


def write_json(path, value):
    staged = path.with_suffix('.tmp')
    staged.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    staged.replace(path)


def read_districts(extract):
    wanted = district_ids(extract)
    expected_count = sum(EXPECTED.values())
    if len(wanted) != expected_count or len(set(wanted.values())) != expected_count:
        raise ValueError(f'Erwartet {expected_count} eindeutige Kreise und Bezirke, gefunden {len(wanted)}.')
    areas = (osmium.FileProcessor(extract).with_areas(osmium.filter.IdFilter(wanted))
             .with_filter(osmium.filter.EntityFilter(osmium.osm.AREA)))
    factory = osmium.geom.GeoJSONFactory()
    districts = defaultdict(dict)
    for area in areas:
        if area.from_way() or area.orig_id() not in wanted:
            continue
        state, district_id = wanted[area.orig_id()]
        geometry = shape(json.loads(factory.create_multipolygon(area)))
        if not geometry.is_valid:
            raise ValueError(f'Ungültige Kreisgrenze: {state}, {district_id}')
        geometry = set_precision(geometry.simplify(0.00015, preserve_topology=True), 0.00001)
        name = area.tags.get('name:de') or area.tags['name']
        districts[state][district_id] = (name, geometry)
    print(f'{sum(map(len, districts.values()))} Grenzen aus dem OSM-Auszug gelesen.', flush=True)
    counts = {state: len(rows) for state, rows in districts.items()}
    if counts != EXPECTED:
        raise ValueError(f'Fehlende oder zusätzliche Grenzen: {counts}')
    return districts


def cached_districts(extract, cache):
    stamp = [extract.stat().st_size, extract.stat().st_mtime_ns]
    if cache and cache.is_file():
        value = json.loads(cache.read_bytes())
        if value['extract'] == stamp:
            return {state: {key: (name, shape(geometry)) for key, (name, geometry) in rows.items()}
                    for state, rows in value['districts'].items()}
    districts = read_districts(extract)
    if cache:
        write_json(cache, {'extract': stamp, 'districts': {
            state: {key: (name, mapping(geometry)) for key, (name, geometry) in rows.items()}
            for state, rows in districts.items()
        }})
    return districts


def settlement_coverage(joined, state_geometry, places_path):
    places = [row for row in json.loads(places_path.read_bytes()) if row['kind'] in {'city', 'town', 'village'}]
    x, y = zip(*[(row['lon'], row['lat']) for row in places])
    prepare(state_geometry)
    inside = contains_xy(state_geometry, x, y)
    near_boundary = joined.buffer(.001)
    prepare(near_boundary)
    return ((contains_xy(near_boundary, x, y) & inside).sum() / inside.sum())


def export_catalog(extract, manifest_name, cache=None):
    districts = cached_districts(extract, cache)

    web = ROOT/'web'
    manifest_path = web/'data'/manifest_name
    manifest = json.loads(manifest_path.read_bytes())
    country = json.loads((web/'data/germany.geojson').read_bytes())
    boundaries = {feature['properties']['id']: shape(feature['geometry']) for feature in country['features']}
    region_roots = {entry['id']: web/entry['root'] for entry in manifest['regions']}
    for state, rows in districts.items():
        joined = unary_union([geometry for _, geometry in rows.values()])
        overlap = sum(geometry.area for _, geometry in rows.values()) - joined.area
        state_geometry = boundaries[state]
        difference = joined.symmetric_difference(state_geometry).area / state_geometry.area
        if overlap / joined.area > .002 or any(not state_geometry.covers(geometry.representative_point()) for _, geometry in rows.values()):
            raise ValueError(f'{state}: Überschneidungen oder unpassende Gebietszuordnung.')
        coverage = settlement_coverage(joined, state_geometry, region_roots[state]/'places.json')
        if coverage < .99:
            raise ValueError(f'{state}: Nur {coverage:.2%} der erfassten Siedlungen liegen im Kreisbestand.')
        folder = web/f'{DISTRICT_CATALOG}{state}'
        folder.mkdir(parents=True, exist_ok=True)
        options = []
        for district_id, (name, geometry) in sorted(rows.items()):
            options.append({'id': district_id, 'name': name})
            write_json(folder/f'{district_id}.json', {'id': district_id, 'name': name, 'bounds': list(geometry.bounds),
                       'border': mapping(geometry), 'outside': mapping(MAP_EXTENT.difference(geometry))})
        write_json(folder/'index.json', {'region': state, 'label': LABELS.get(state, 'Landkreis oder kreisfreie Stadt'),
                   'source': 'OpenStreetMap', 'districts': options})
        (folder/'.htaccess').write_text('<IfModule mod_headers.c>\nHeader set Cache-Control "public, max-age=604800"\n</IfModule>\n', encoding='utf-8')
        print(f'{state}: {len(options)} Gebiete, {coverage:.2%} Siedlungsabdeckung, {difference:.2%} Flächenabweichung', flush=True)
    for entry in manifest['regions']:
        entry['districtIndex'] = f'{DISTRICT_CATALOG}{entry["id"]}/index.json'
    write_json(manifest_path, manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('extract', nargs='?', type=Path)
    parser.add_argument('--nationwide', action='store_true')
    parser.add_argument('--manifest', default='germany.json')
    parser.add_argument('--geometry-cache', type=Path)
    args = parser.parse_args()
    if args.nationwide:
        export_catalog(args.extract or ROOT/'data/raw/germany/germany.osm.pbf', args.manifest, args.geometry_cache)
        return
    extract = args.extract or ROOT/'data/raw/brandenburg.osm.pbf'
    result = build(extract)
    target = ROOT / f'web/data/districts/{STATE}.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    write_json(target, result)
    print(f'{len(result["districts"])} Kreise und kreisfreie Städte: {target.name}', flush=True)


if __name__ == '__main__':
    main()
