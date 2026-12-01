"""Lokal gebundener Webserver mit validierten Punktanfragen."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".vendor-python"))
sys.path.insert(0, str(ROOT))

import argparse
import json
import math
import mimetypes
import threading
from functools import partial, lru_cache
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

import numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely.geometry import shape, Point, LineString
from scripts.catalog import CATALOG
from scripts.country_routes import CountryRoutes
from scripts.detail_grid import DetailGrid

OUT = ROOT / "data/processed"
WEB = ROOT / "web"
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("application/geo+json", ".geojson")


class Routes:
    def __init__(self):
        self.coords = np.load(OUT / "network_coords.npz")
        self.lon, self.lat = self.coords["lon"], self.coords["lat"]
        active = np.load(OUT / "active_nodes.npy")
        self.active = active
        self.tree = cKDTree(np.c_[self.coords["x"][active], self.coords["y"][active]])
        self.fields_file = np.load(OUT / "route_fields.npz")
        self.categories = tuple(key.removesuffix('_distance') for key in self.fields_file.files if key.endswith('_distance'))
        self.seeds = json.loads((OUT / "route_seeds.json").read_text(encoding="utf-8"))
        self.facilities = {row["id"]: row for row in json.loads((OUT / "facilities.json").read_text(encoding="utf-8"))}
        self.project = Transformer.from_crs(4326, 25833, always_xy=True)
        boundaries = json.loads((WEB / "data/boundaries.geojson").read_text(encoding="utf-8"))
        self.area = shape(boundaries["features"][0]["geometry"])
        for item in boundaries["features"][1:]:
            self.area = self.area.union(shape(item["geometry"]))

    @lru_cache(maxsize=3)
    def fields_for(self, category):
        return self.fields_file[f"{category}_distance"], self.fields_file[f"{category}_pred"]

    def query(self, lon, lat, category):
        if category not in self.categories or not math.isfinite(lon) or not math.isfinite(lat):
            raise ValueError("Ungültige Kategorie oder Koordinaten.")
        if not (11 <= lon <= 15.2 and 51 <= lat <= 54) or not self.area.covers(Point(lon, lat)):
            raise ValueError("Bitte einen Punkt in Brandenburg oder Berlin auswählen.")
        if not self.seeds[category]:
            return {"status": "unavailable", "message": "Für diese Unterkategorie sind im verwendeten OSM-Bestand keine ausreichend belegten Standorte vorhanden. Das bedeutet nicht, dass das Angebot fehlt."}
        x, y = self.project.transform(lon, lat)
        connector, nearest = self.tree.query([x, y])
        node = int(self.active[nearest])
        distance, pred = self.fields_for(category)
        if connector > 700 or not math.isfinite(float(distance[node])):
            return {"status": "unavailable", "message": "Für diesen Punkt ist im Modell keine Verbindung berechenbar. Das ist kein Nachweis fehlender Versorgung.", "connector_m": round(float(connector))}
        sequence, current = [], node
        for _ in range(100000):
            sequence.append(current)
            following = int(pred[current])
            if following == len(self.lon):
                break
            if following < 0 or following >= len(self.lon):
                return {"status": "unavailable", "message": "Keine vollständige Modellverbindung vorhanden."}
            current = following
        else:
            return {"status": "unavailable", "message": "Verbindung überschreitet die Modellgrenze."}
        target = self.seeds[category].get(str(sequence[-1]))
        if target is None:
            return {"status": "unavailable", "message": "Zielzuordnung im Modell nicht verfügbar."}
        site = self.facilities[target["id"]]
        coordinates = [[lon, lat]] + [[float(self.lon[i]), float(self.lat[i])] for i in sequence] + [[site["lon"], site["lat"]]]
        geometry = LineString(coordinates).simplify(0.00003)
        minutes = float(distance[node]) + float(connector) / (4000 / 60)
        return {"status": "ok", "minutes": round(minutes, 1), "km": round(minutes * 4 / 60, 2), "meters": round(minutes * (4000 / 60)),
                "connector_m": round(float(connector)), "destination_connector_m": site["connector_m"],
                "facility": {key: site.get(key) for key in ("id", "name", "city", "street", "region", "lon", "lat")},
                "geometry": {"type": "LineString", "coordinates": list(geometry.coords)}}


class Handler(SimpleHTTPRequestHandler):
    routes = None
    country_routes = None
    detail_grid = None
    route_lock = threading.RLock()

    @staticmethod
    def country_ready():
        manifest = WEB / 'data/germany.json'
        if not manifest.exists(): return False
        regions = json.loads(manifest.read_text(encoding='utf-8')).get('regions', [])
        return len(regions) == 16 and all(row.get('ready') for row in regions)

    @classmethod
    def route_query(cls, lon, lat, category, region):
        with cls.route_lock:
            if cls.country_ready():
                if cls.country_routes is None: cls.country_routes = CountryRoutes()
                backend = cls.country_routes
            else:
                if region not in {'', 'DE-BB', 'DE-BE'}:
                    raise ValueError('Landesdaten werden noch berechnet.')
                if cls.routes is None: cls.routes = Routes()
                backend = cls.routes
        if isinstance(backend, CountryRoutes):
            return backend.query(lon, lat, category, region or 'DE-BB')
        return backend.query(lon, lat, category)

    def log_message(self, format, *args):
        # Do not persist selected coordinates from individual point queries.
        if not self.path.startswith("/api/"):
            super().log_message(format, *args)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path=='/api/grid':
            try:
                params=parse_qs(parsed.query)
                bounds=tuple(float(value) for value in params.get('bbox',[''])[0].split(','))
                categories=params.get('categories',[''])[0].split(',')
                with self.route_lock:
                    if self.country_routes is None:type(self).country_routes=CountryRoutes()
                    if self.detail_grid is None:type(self).detail_grid=DetailGrid(self.country_routes)
                    grid=self.detail_grid
                self.send_json(grid.query(params.get('region',[''])[0],bounds,categories,params.get('kind',['heat'])[0]))
            except (ValueError,OverflowError):self.send_json({'status':'error','message':'Ungültiger oder zu großer Detailausschnitt. Bitte weiter hineinzoomen.'},400)
            return
        if parsed.path == "/api/route":
            try:
                params = parse_qs(parsed.query)
                result = self.route_query(float(params.get("lon", [""])[0]), float(params.get("lat", [""])[0]), params.get("category", [""])[0], params.get('region', [''])[0])
                self.send_json(result)
            except (ValueError, OverflowError):
                self.send_json({"status": "error", "message": "Bitte eine gültige Kategorie und einen Punkt im gewählten Bundesland auswählen."}, 400)
            return
        if parsed.path == "/api/health":
            self.send_json({"status": "ok", "routing": "walking", "categories": list(CATALOG), 'ready_regions': 16 if self.country_ready() else 1})
            return
        return super().do_GET()

    def send_json(self, value, status=200):
        body = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def list_directory(self, path):
        self.send_error(403, "Directory listing disabled")
        return None


class AtlasServer(ThreadingHTTPServer):
    # A layer switch can request several map files at once.
    request_queue_size = 64


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = AtlasServer(("127.0.0.1", args.port), partial(Handler, directory=str(WEB)))
    print(f"WohnRadiant: http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
