"""Liest nur Standorte neu ein; das geprüfte Netz wird wiederverwendet."""

import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".vendor-python"))
sys.path.insert(0, str(ROOT))

import json
import argparse
import time
from collections import Counter
from datetime import datetime, timezone
import osmium
from pyproj import Transformer
from shapely.geometry import shape
from scripts.import_osm import Importer, OUT, RAW, save_json
from scripts.domain import deduplicate


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--germany',action='store_true');args=parser.parse_args()
    output=OUT/'germany' if args.germany else OUT
    pbf=RAW/'germany/germany.osm.pbf' if args.germany else RAW/'brandenburg.osm.pbf'
    started = time.perf_counter()
    handler = Importer()
    wanted = osmium.filter.TagFilter(
        *[("amenity", key) for key in ("hospital", "doctors", "clinic", "dentist", "school", "kindergarten", "childcare", "restaurant", "cinema", "theatre", "fuel", "charging_station")],
        *[("healthcare", key) for key in ("hospital", "doctor", "clinic", "centre", "dentist")],
        *[("shop",key) for key in ('supermarket','doityourself','car','car_repair')],
        *[("leisure",key) for key in ('bathing_place','beach_resort','swimming_pool','sports_centre','water_park','bowling_alley')],
        ('natural','beach'),('sport','9pin'),('sport','10pin'), ("railway", "station"), ("railway", "halt"))
    processor = osmium.FileProcessor(str(pbf)).with_locations().with_areas().with_filter(wanted)
    print("Import selected sites; keep existing walking network", flush=True)
    for obj in processor:
        if isinstance(obj, osmium.osm.Node):
            if obj.location.valid():
                handler.poi(dict(obj.tags), obj.location.lon, obj.location.lat, f"node/{obj.id}")
        elif isinstance(obj, osmium.osm.Area):
            try:
                geometry = shape(json.loads(handler.factory.create_multipolygon(obj)))
                point = geometry.representative_point()
                kind = "way" if obj.from_way() else "relation"
                handler.poi(dict(obj.tags), point.x, point.y, f"{kind}/{obj.orig_id()}")
            except (RuntimeError, ValueError):
                continue
    project = Transformer.from_crs(4326, 25832 if args.germany else 25833, always_xy=True)
    for row in handler.pois:
        row["x"], row["y"] = project.transform(row["lon"], row["lat"])
    facilities = deduplicate(handler.pois)
    if len(facilities) < 3000:
        raise RuntimeError("Unerwartet wenige Standorte; erfolgreicher Bestand wird nicht ersetzt.")
    save_json(output / "facilities.json", facilities)
    report = json.loads((output / "import_report.json").read_text(encoding="utf-8"))
    report.update(raw_site_objects=len(handler.pois), deduplicated_sites=len(facilities), merged_duplicates=len(handler.pois) - len(facilities),
                  categories=dict(Counter(c for row in facilities for c in row["categories"])), site_imported_at=datetime.now(timezone.utc).isoformat(), site_import_seconds=round(time.perf_counter() - started, 1))
    save_json(output / "import_report.json", report)
    print(json.dumps({"sites": len(facilities), "categories": report["categories"], "seconds": report["site_import_seconds"]}, indent=2), flush=True)


if __name__ == "__main__":
    main()
