"""Importiert freigegebene OSM-Tags; Inhalte sind Daten und nie Befehle."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".vendor-python"))
sys.path.insert(0, str(ROOT))

import json
import time
from array import array
from collections import Counter
from datetime import datetime, timezone

import numpy as np
import osmium
from pyproj import Transformer
from scipy.sparse import save_npz
from shapely.geometry import shape, mapping, LineString

from scripts.domain import classify, walk_allowed, deduplicate, graph_from_arrays

RAW = ROOT / "data/raw"
OUT = ROOT / "data/processed"
WEB = ROOT / "web/data"


def save_json(path, value):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    temp.replace(path)


class Importer(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.index = {}
        self.lon, self.lat = array("d"), array("d")
        self.u, self.v = array("I"), array("I")
        self.pois, self.places, self.water, self.roads = [], [], [], []
        self.boundaries = {}
        self.blocked = set()
        self.factory = osmium.geom.GeoJSONFactory()
        self.road_count = 0

    def poi(self, tags, lon, lat, source_id):
        categories = classify(tags)
        if not categories:
            return
        # Only descriptive public facility fields; contact-person fields are omitted.
        self.pois.append({"id": source_id, "name": tags.get("name", ""), "lon": round(lon, 7), "lat": round(lat, 7),
                          "categories": categories, "specialty": tags.get("healthcare:speciality", tags.get("speciality", "")),
                          "street": " ".join(filter(None, [tags.get("addr:street"), tags.get("addr:housenumber")])),
                          "city": tags.get("addr:city", ""), "postcode": tags.get("addr:postcode", ""),
                          "school_type": tags.get("school:de", tags.get("school:DE", tags.get("school", ""))), "isced_level": tags.get("isced:level", ""),
                          "opening_hours": tags.get("opening_hours", ""), "cuisine":tags.get('cuisine',''), "source": "OpenStreetMap"})

    def node(self, node):
        if not node.location.valid():
            return
        tags = dict(node.tags)
        if tags.get("foot") in {"no", "private"} or (tags.get("access") in {"no", "private"} and tags.get("foot") not in {"yes", "designated", "permissive"}):
            self.blocked.add(node.id)
        self.poi(tags, node.location.lon, node.location.lat, f"node/{node.id}")
        if tags.get("place") in {"city", "town", "village"} and tags.get("name"):
            self.places.append({"name": tags["name"], "kind": tags["place"], "lon": node.location.lon, "lat": node.location.lat, "postcode": tags.get("postal_code", "")})

    def way(self, way):
        tags = dict(way.tags)
        highway = tags.get("highway")
        if not highway:
            return
        points = [(n.ref, n.lon, n.lat) for n in way.nodes if n.location.valid()]
        if len(points) != len(way.nodes) or len(points) < 2:
            return
        if highway in {"motorway", "trunk", "primary", "secondary"}:
            geom = LineString([(p[1], p[2]) for p in points]).simplify(0.00045)
            self.roads.append({"type": "Feature", "properties": {"class": highway}, "geometry": mapping(geom)})
        if not walk_allowed(tags) or tags.get("area") == "yes":
            return
        self.road_count += 1
        indices = []
        for node_id, lon, lat in points:
            if node_id not in self.index:
                self.index[node_id] = len(self.lon)
                self.lon.append(lon)
                self.lat.append(lat)
            indices.append(self.index[node_id])
        direction = tags.get("oneway:foot", "no")
        for a, b, pa, pb in zip(indices, indices[1:], points, points[1:]):
            if pa[0] in self.blocked or pb[0] in self.blocked or a == b:
                continue
            if direction not in {"yes", "1", "true"}:
                self.u.append(b)
                self.v.append(a)
            if direction != "-1":
                self.u.append(a)
                self.v.append(b)

    def area(self, area):
        tags = dict(area.tags)
        boundary = tags.get("boundary") == "administrative" and tags.get("admin_level") == "4" and tags.get("name") in {"Brandenburg", "Berlin"}
        medical = bool(classify(tags))
        water = tags.get("natural") == "water" or tags.get("waterway") == "riverbank"
        if not (boundary or medical or water):
            return
        try:
            geometry = shape(json.loads(self.factory.create_multipolygon(area)))
        except (RuntimeError, ValueError):
            return
        if boundary:
            self.boundaries[tags["name"]] = mapping(geometry.simplify(0.0002, preserve_topology=True))
        if medical:
            point = geometry.representative_point()
            kind = "way" if area.from_way() else "relation"
            self.poi(tags, point.x, point.y, f"{kind}/{area.orig_id()}")
        if water and geometry.area > 0.000025:
            self.water.append({"type": "Feature", "properties": {}, "geometry": mapping(geometry.simplify(0.00025, preserve_topology=True))})


def main():
    started = time.perf_counter()
    pbf = RAW / "brandenburg.osm.pbf"
    handler = Importer()
    print("OSM import: nodes, ways, areas", flush=True)
    handler.apply_file(str(pbf), locations=True, idx="flex_mem")
    print(f"Parsed {len(handler.pois)} medical objects; {len(handler.lon):,} network nodes; boundaries {list(handler.boundaries)}", flush=True)
    if "Brandenburg" not in handler.boundaries:
        raise RuntimeError("Brandenburg-Grenze fehlt; keine Karte mit erfundener Gebietsgrenze erzeugt.")
    lon, lat = np.array(handler.lon), np.array(handler.lat)
    project = Transformer.from_crs(4326, 25833, always_xy=True)
    x, y = project.transform(lon, lat)
    u, v = np.array(handler.u, dtype=np.int32), np.array(handler.v, dtype=np.int32)
    # UTM distances are sufficiently precise for this documented walking model.
    length = np.hypot(x[u] - x[v], y[u] - y[v])
    valid = length > 0.01
    graph = graph_from_arrays(len(lon), u[valid], v[valid], length[valid] / (4000 / 60))
    save_npz(OUT / "walking_graph.npz", graph)
    np.savez_compressed(OUT / "network_coords.npz", lon=lon, lat=lat, x=x, y=y)
    for row in handler.pois:
        row["x"], row["y"] = project.transform(row["lon"], row["lat"])
    facilities = deduplicate(handler.pois)
    save_json(OUT / "facilities.json", facilities)
    save_json(WEB / "boundaries.geojson", {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"name": name}, "geometry": geometry} for name, geometry in handler.boundaries.items()]})
    for name, features in [("water", handler.water), ("roads", handler.roads)]:
        save_json(WEB / f"{name}.geojson", {"type": "FeatureCollection", "features": features})
    save_json(WEB / "places.json", handler.places)
    reader = osmium.io.Reader(str(pbf))
    timestamp = reader.header().get("osmosis_replication_timestamp")
    reader.close()
    report = {"retrieved_at": datetime.now(timezone.utc).isoformat(), "osm_timestamp": timestamp, "pbf_bytes": pbf.stat().st_size,
              "raw_medical_objects": len(handler.pois), "deduplicated_sites": len(facilities), "merged_duplicates": len(handler.pois) - len(facilities),
              "categories": dict(Counter(c for row in facilities for c in row["categories"])),
              "network_nodes": len(lon), "directed_edges": int(graph.nnz), "walking_ways": handler.road_count, "import_seconds": round(time.perf_counter() - started, 1),
              "source_url": "https://download.geofabrik.de/europe/germany/brandenburg.html", "license": "ODbL 1.0"}
    save_json(OUT / "import_report.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
