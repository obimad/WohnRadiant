"""Strukturprüfung der OSM-Bahnhofstags ohne neue Geodatenabfrage."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".vendor-python"))
import osmium
import json
from collections import Counter

counts = Counter()
for obj in osmium.FileProcessor(str(ROOT / "data/raw/brandenburg.osm.pbf")).with_filter(osmium.filter.TagFilter(("railway", "station"), ("railway", "halt"))):
    if isinstance(obj, osmium.osm.Node):
        tags = dict(obj.tags)
        counts[(tags.get('railway', ''), tags.get('station', ''), tags.get('train', ''), tags.get('subway', ''), tags.get('network', ''))] += 1
rows = [{'railway': key[0], 'station': key[1], 'train': key[2], 'subway': key[3], 'network': key[4], 'count': count} for key, count in counts.most_common()]
(ROOT / '.research/rail-tags.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
print('Rail tag structure saved', len(rows))
