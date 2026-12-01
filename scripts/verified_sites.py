"""Merge individual verified operator records without matching by name alone."""

import json
import re
from urllib.parse import urlsplit

from scripts.catalog import CATALOG


def merge_verified_sites(base_rows, source, project):
    if not source.is_file():
        return
    by_id = {row['id']: row for row in base_rows}
    supplemental = json.loads(source.read_text(encoding='utf-8'))
    seen = set()
    for entry in supplemental:
        site_id = entry['id']
        categories = entry['categories']
        sources = {key: entry['verification_url'] for key in categories}
        sources.update(entry.get('verification_sources', {}))
        if site_id in seen or not categories or set(categories) - CATALOG.keys():
            raise ValueError(f'Ungültiger geprüfter Standort: {site_id}')
        if sources.keys() != set(categories):
            raise ValueError(f'Ungültiger Kategorienbezug: {site_id}')
        for value in sources.values():
            verification = urlsplit(value)
            if verification.scheme != 'https' or not verification.hostname or verification.username or verification.password:
                raise ValueError(f'Ungültiger Quellenlink: {site_id}')
        seen.add(site_id)
        if site_id.startswith('verified/'):
            if not re.fullmatch(r'way/\d+|node/\d+|relation/\d+', entry['geocode_osm_id']):
                raise ValueError(f'Kein belegter Adressbezug: {site_id}')
            lon, lat = entry['lon'], entry['lat']
            if not (5 < lon < 16 and 47 < lat < 56):
                raise ValueError(f'Ungültige Adresse: {site_id}')
            row = by_id.get(site_id)
            if row is None:
                row = {'id': site_id, 'categories': []}
                base_rows.append(row)
            x, y = project.transform(lon, lat)
            for key in ('name', 'lon', 'lat', 'street', 'city', 'postcode', 'geocode_osm_id'):
                row[key] = entry[key]
            row.update(x=x, y=y, source='Betreiberangabe; Position aus OSM', source_ids=[])
        else:
            row = by_id.get(site_id)
            if row is None or row['name'] != entry['name']:
                raise ValueError(f'Zu prüfender OSM-Standort hat sich geändert: {site_id}')
            for key in ('street', 'city', 'postcode'):
                if key in entry:
                    row[key] = entry[key]
        row['categories'] = list(dict.fromkeys([*row['categories'], *categories]))
        row['verification_url'] = entry['verification_url']
        row['verification_sources'] = sources
