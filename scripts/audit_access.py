"""Compare the same map points in the previous and candidate national packages."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.vendor-python'))
sys.path.insert(0, str(ROOT))

from PIL import Image
from pyproj import Transformer
from scripts.country_routes import CountryRoutes
from scripts.import_osm import save_json

WEB = ROOT / 'web'
DOCS = ROOT / 'docs'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def read_packages(manifest_name):
    manifest = read_json(WEB / 'data' / manifest_name)
    return {
        row['id']: (WEB / row['root'], read_json(WEB / row['root'] / 'report.json'))
        for row in manifest['regions']
    }


def metres_at(package, category, lon, lat, project):
    directory, report = package
    if category not in report['categories']:
        return None
    top_left, _, bottom_right, _ = report['image_coordinates']
    west, north = project.transform(*top_left)
    east, south = project.transform(*bottom_right)
    x, y = project.transform(lon, lat)
    with Image.open(directory / f'values-{category}.png') as image:
        ix = round((x - west) / (east - west) * (image.width - 1))
        iy = round((north - y) / (north - south) * (image.height - 1))
        if not (0 <= ix < image.width and 0 <= iy < image.height):
            return None
        red, green, blue, alpha = image.getpixel((ix, iy))
    return red * 65536 + green * 256 + blue if alpha == 255 else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--before', default='germany.json')
    parser.add_argument('--candidate', default='germany.pending.json')
    args = parser.parse_args()
    before = read_packages(args.before)
    candidate = read_packages(args.candidate)
    mercator = Transformer.from_crs(4326, 3857, always_xy=True)
    samples = read_json(DOCS / 'yellow-spot-samples.json')
    samples.extend([
        {'category': 'pediatric', 'place': 'Herzberg (Elster)', 'region': 'DE-BB', 'lon': 13.2358585, 'lat': 51.6924078},
        {'category': 'ice_cream', 'place': 'Forst (Lausitz)', 'region': 'DE-BB', 'lon': 14.6455395, 'lat': 51.7438586},
    ])
    examples = {
        ('hospital', 'Aalen'): ('way/398683625', 4000),
        ('swimming_pool', 'Wismar'): ('way/254818779', 4000),
        ('pediatric', 'Herzberg (Elster)'): ('verified/herzberg-kinderarzt-torgauer-35a', 2500),
    }
    routes = CountryRoutes()
    results = []
    for sample in samples:
        category, place, code, lon, lat = (
            sample[key] for key in ('category', 'place', 'region', 'lon', 'lat')
        )
        result = {key: sample[key] for key in ('category', 'place', 'region', 'lon', 'lat')}
        result['old_raster_m'] = metres_at(before[code], category, lon, lat, mercator)
        result['new_raster_m'] = metres_at(candidate[code], category, lon, lat, mercator)
        if (category, place) in examples:
            expected_id, limit_m = examples[category, place]
            route = routes.query(lon, lat, category, code)
            assert route['status'] == 'ok', result
            assert route['facility']['id'] == expected_id, route['facility']
            assert route['meters'] < limit_m, route['meters']
            assert result['new_raster_m'] is not None and result['new_raster_m'] < limit_m, result
            result['point_check'] = {
                'metres': route['meters'],
                'target': route['facility']['name'],
                'id': route['facility']['id'],
                'origin_connector_m': route['connector_m'],
                'target_connector_m': route['destination_connector_m'],
            }
        results.append(result)
    version = next(iter(candidate.values()))[0].parent.name
    save_json(DOCS / 'zugang-stichproben.json', {'candidate': version, 'samples': results})
    for result in results:
        print(result['category'], result['place'], result['old_raster_m'], result['new_raster_m'],
              result.get('point_check', {}).get('metres', ''), flush=True)


if __name__ == '__main__':
    main()
