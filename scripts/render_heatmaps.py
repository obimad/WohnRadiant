"""Erzeugt nur neue Kartenbilder; numerische Felder bleiben unverändert."""

import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".vendor-python"))
sys.path.insert(0, str(ROOT))

import json
from datetime import datetime, timezone
import numpy as np
from PIL import Image
from pyproj import Transformer
from shapely.geometry import shape
from shapely import contains_xy, transform
from scripts.heatmap import COLORS, VISUALIZATION, colorize
from scripts.import_osm import save_json, OUT, WEB


def main():
    report = json.loads((WEB / "report.json").read_text(encoding="utf-8"))
    boundaries = json.loads((WEB / "boundaries.geojson").read_text(encoding="utf-8"))
    wgs = shape(next(row["geometry"] for row in boundaries["features"] if row["properties"]["name"] == "Brandenburg"))
    project = Transformer.from_crs(4326, 25833, always_xy=True)
    boundary = transform(wgs, project.transform, interleaved=False)
    mercator = Transformer.from_crs(4326, 3857, always_xy=True)
    merc_to_utm = Transformer.from_crs(3857, 25833, always_xy=True)
    west, north = report["image_coordinates"][0]
    east, south = report["image_coordinates"][2]
    mw, ms = mercator.transform(west, south)
    me, mn = mercator.transform(east, north)
    width = 720
    height = int(width * (mn - ms) / (me - mw))
    mx, my = np.meshgrid(np.linspace(mw, me, width), np.linspace(mn, ms, height))
    ux, uy = merc_to_utm.transform(mx, my)
    grid = report["grid"]
    ix = np.floor((ux - grid["minx"]) / grid["step_m"]).astype(int)
    iy = np.floor((grid["maxy"] - uy) / grid["step_m"]).astype(int)
    inside = contains_xy(boundary, ux, uy) & (ix >= 0) & (ix < grid["width"]) & (iy >= 0) & (iy < grid["height"])
    ix, iy = np.clip(ix, 0, grid["width"] - 1), np.clip(iy, 0, grid["height"] - 1)
    with np.load(OUT / "route_fields.npz") as fields:
        for category in report["category_specs"]:
            values = fields[f"{category}_grid"]
            rgba = colorize(values[iy, ix], inside)
            path = WEB / f"heat-{category}.png"
            temporary = path.with_suffix('.tmp.png')
            Image.fromarray(rgba).save(temporary)
            temporary.replace(path)
    report["colors"] = COLORS
    report["visualization"] = VISUALIZATION
    report["limitations"] = [text.replace('Graue Flächen:', 'Schraffierte Flächen:') for text in report.get("limitations", [])]
    report["presentation_updated_at"] = datetime.now(timezone.utc).isoformat()
    save_json(WEB / "report.json", report)
    print(json.dumps({"rendered_layers": len(report["category_specs"]), "visualization": VISUALIZATION, "numeric_fields": "unchanged"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
