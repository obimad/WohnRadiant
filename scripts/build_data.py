"""Berechnet reproduzierbare Fußwegefelder und unabhängige Kartenbilder."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".vendor-python"))
sys.path.insert(0, str(ROOT))

import csv
import json
import time
from datetime import datetime, timezone

import numpy as np
from PIL import Image
from pyproj import Transformer
from scipy.sparse import load_npz
from scipy.spatial import cKDTree
from shapely.geometry import shape
from shapely import contains_xy, transform

from scripts.domain import to_targets, encode_minutes
from scripts.import_osm import save_json, OUT, WEB, RAW
from scripts.catalog import CATALOG, FAMILIES, GROUPS
from scripts.heatmap import COLORS, BREAKS, VISUALIZATION, colorize

CATEGORIES = tuple(CATALOG)
MAX_CONNECTOR_M = 700


def registry_audit():
    path = ROOT / ".research/krankenhaeuser.csv"
    if not path.exists():
        return {"status": "not_downloaded"}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter=";")
        rows = list(reader)
        columns = reader.fieldnames
    return {"status": "downloaded", "rows": len(rows), "has_coordinates": False,
            "columns": columns, "license": "dl-zero-de/2.0 (laut heruntergeladenen Metadaten)",
            "source_url": "https://service.brandenburg.de/service/de/adressen/kommunalverzeichnis/krankenhaeuser.csv",
            "usage": "Separates Adressverzeichnis; mangels verifizierter Koordinaten noch nicht als zusätzliche Standorte in der Karte.",
            "names": [row.get("ORGANISATION", "") for row in rows]}


def main():
    started = time.perf_counter()
    facilities = json.loads((OUT / "facilities.json").read_text(encoding="utf-8"))
    imported = json.loads((OUT / "import_report.json").read_text(encoding="utf-8"))
    boundaries = json.loads((WEB / "boundaries.geojson").read_text(encoding="utf-8"))
    bb_wgs = shape(next(f["geometry"] for f in boundaries["features"] if f["properties"]["name"] == "Brandenburg"))
    berlin_feature = next((f for f in boundaries["features"] if f["properties"]["name"] == "Berlin"), None)
    project = Transformer.from_crs(4326, 25833, always_xy=True)
    unproject = Transformer.from_crs(25833, 4326, always_xy=True)
    bb = transform(bb_wgs, project.transform, interleaved=False)
    graph = load_npz(OUT / "walking_graph.npz")
    coords = np.load(OUT / "network_coords.npz")
    active = np.flatnonzero((np.diff(graph.indptr) > 0) | (np.asarray(graph.sum(axis=0)).ravel() > 0))
    np.save(OUT / "active_nodes.npy", active)
    tree = cKDTree(np.c_[coords["x"][active], coords["y"][active]])
    for row in facilities:
        row["region"] = "Brandenburg" if bb_wgs.covers(shape({"type": "Point", "coordinates": [row["lon"], row["lat"]]})) else "Berlin / Randgebiet"
        connector, index = tree.query([row["x"], row["y"]])
        row["network_node"] = int(active[index])
        row["connector_m"] = round(float(connector), 1)
        row["routable"] = bool(connector <= 500)
        row["name"] = row["name"] or f"{CATALOG.get(row['categories'][0], {}).get('singular', 'Standort')} ohne Namensangabe"

    step = 1000
    minx, miny, maxx, maxy = bb.bounds
    minx, miny = np.floor(np.array([minx, miny]) / step) * step
    maxx, maxy = np.ceil(np.array([maxx, maxy]) / step) * step
    xs, ys = np.arange(minx + step / 2, maxx, step), np.arange(maxy - step / 2, miny, -step)
    xx, yy = np.meshgrid(xs, ys)
    mask = contains_xy(bb, xx, yy)
    connectors, nearest = tree.query(np.c_[xx.ravel(), yy.ravel()])
    nearest = active[nearest].reshape(xx.shape)
    connectors = connectors.reshape(xx.shape)
    valid_grid = mask & (connectors <= MAX_CONNECTOR_M)

    # Web images use a Web Mercator grid and nearest-cell reprojection of the numerical UTM raster.
    mercator = Transformer.from_crs(4326, 3857, always_xy=True)
    from_mercator = Transformer.from_crs(3857, 4326, always_xy=True)
    merc_to_utm = Transformer.from_crs(3857, 25833, always_xy=True)
    west, south, east, north = bb_wgs.bounds
    mw, ms = mercator.transform(west, south)
    me, mn = mercator.transform(east, north)
    image_width = 720
    image_height = int(image_width * (mn - ms) / (me - mw))
    mx, my = np.meshgrid(np.linspace(mw, me, image_width), np.linspace(mn, ms, image_height))
    ux, uy = merc_to_utm.transform(mx, my)
    ix, iy = np.floor((ux - minx) / step).astype(int), np.floor((maxy - uy) / step).astype(int)
    image_mask = contains_xy(bb, ux, uy) & (ix >= 0) & (ix < len(xs)) & (iy >= 0) & (iy < len(ys))
    ix, iy = np.clip(ix, 0, len(xs) - 1), np.clip(iy, 0, len(ys) - 1)

    fields, summary, seed_maps = {}, {}, {}
    for category in CATEGORIES:
        selected = [row for row in facilities if category in row["categories"]]
        routable = [row for row in selected if row["routable"]]
        targets = [(row["network_node"], row["connector_m"] / (4000 / 60)) for row in routable]
        print(f"Calculate {category}: {len(selected)} sites, {len(targets)} network targets", flush=True)
        distance, pred = to_targets(graph, targets)
        fields[f"{category}_distance"] = distance.astype(np.float32)
        fields[f"{category}_pred"] = pred.astype(np.int32)
        seeds = {}
        for row in routable:
            node = str(row["network_node"])
            if node not in seeds or row["connector_m"] < seeds[node]["connector_m"]:
                seeds[node] = {"id": row["id"], "connector_m": row["connector_m"]}
        seed_maps[category] = seeds
        values = distance[nearest] + connectors / (4000 / 60)
        values[~valid_grid] = np.inf
        finite = np.isfinite(values) & mask
        rgba = colorize(values[iy, ix], image_mask)
        image_path = WEB / f"heat-{category}.png"
        Image.fromarray(rgba).save(image_path)
        fields[f"{category}_grid"] = values.astype(np.float32)
        bb_sites = [row for row in selected if row["region"] == "Brandenburg"]
        summary[category] = {"total": len(selected), "brandenburg": len(bb_sites), "outside": len(selected) - len(bb_sites),
                             "routable": len(routable), "unconnected": len(selected) - len(routable),
                             "computed_cells": int(finite.sum()), "missing_cells": int((mask & ~finite).sum()),
                             "median_minutes": encode_minutes(np.median(values[finite])) if finite.any() else None,
                             "median_km": round(float(np.median(values[finite])) * 4 / 60, 2) if finite.any() else None}

    np.savez_compressed(OUT / "route_fields.npz", **fields)
    save_json(OUT / "route_seeds.json", seed_maps)
    save_json(OUT / "facilities.json", facilities)
    public_facilities = [{k: v for k, v in row.items() if k not in {"x", "y", "network_node"}} for row in facilities]
    save_json(WEB / "facilities.json", public_facilities)
    native_grid = {"crs": "EPSG:25833", "step_m": step, "minx": float(minx), "maxy": float(maxy), "width": len(xs), "height": len(ys), "valid_cells": int(mask.sum())}
    save_json(OUT / "grid.json", native_grid)
    report = {**imported, "built_at": datetime.now(timezone.utc).isoformat(), "categories": summary, "registry": registry_audit(),
              "category_specs": CATALOG, "family_specs": FAMILIES, "group_specs": GROUPS,
              "visualization": VISUALIZATION,
              "grid": native_grid, "max_origin_connector_m": MAX_CONNECTOR_M, "max_facility_connector_m": 500,
              "image_coordinates": [[west, north], [east, north], [east, south], [west, south]],
              "colors": COLORS, "breaks_minutes": BREAKS, "breaks_km": [value * 4 / 60 for value in BREAKS], "build_seconds": round(time.perf_counter() - started, 1),
              "limitations": ["OSM-Bestand ist nicht vollständig und nicht amtlich als Versorgungsbestand bestätigt.",
                              "Unbekannte Fachrichtungen werden nicht als Haus- oder Kinderarzt geraten.",
                              "Krankenhaus-Fachgebiete beruhen nur auf expliziten OSM-Fachrichtungs-Tags; konkrete Operationen sind damit nicht belegt.",
                              "Schulformen werden nur aus expliziten Tags, Primarstufe oder einer eindeutigen Bezeichnung abgeleitet. Entfernung bedeutet keinen Schulaufnahmeanspruch, Kitaplatz oder bestimmten Zugtakt.",
                              "Fußwege mit konstant 4 km/h; Zu- und Abwege zum nächsten Netzknoten als Luftlinie modelliert.",
                              "Zugangs-Tags und einfache Fuß-Einbahnrichtungen werden berücksichtigt; keine vollständige Prüfung von Barrieren, Abbiegerelationen, Öffnungszeiten oder aktuellen Sperrungen.",
                              "Keine Termine, Aufnahmekapazitäten, Akut- oder Notfallversorgungsbewertung.",
                              "Berlin wird mitgerechnet. Weitere Nachbarländer und Polen sind außerhalb dieses Extrakts nicht systematisch enthalten.",
                              "Schraffierte Flächen: keine berechenbare Verbindung im Modell oder zu weiter Zugang zum Netz; kein Nachweis fehlender Versorgung.",
                              "Rasterwerte repräsentieren Zellmittelpunkte. Einzelne Wohnadressen können deutlich abweichen."]}
    save_json(WEB / "report.json", report)
    print(json.dumps({"categories": summary, "grid": native_grid, "registry_rows": report["registry"].get("rows"), "seconds": report["build_seconds"]}, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
