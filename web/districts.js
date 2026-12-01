const rings = geometry => geometry.type === 'Polygon' ? geometry.coordinates : geometry.coordinates.flat();

export function intersectBounds(a, b) {
  const bounds = [Math.max(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.min(a[3], b[3])];
  return bounds[0] < bounds[2] && bounds[1] < bounds[3] ? bounds : null;
}

function crossings(boundaries, lat) {
  const values = [];
  for (const ring of boundaries) {
    for (let i = 1; i < ring.length; i++) {
      const [x0, y0] = ring[i - 1];
      const [x1, y1] = ring[i];
      if ((y0 > lat) !== (y1 > lat)) values.push(x0 + (lat - y0) * (x1 - x0) / (y1 - y0));
    }
  }
  return values;
}

export function inDistrict(district, lon, lat) {
  const [west, south, east, north] = district.bounds;
  if (lon < west || lon > east || lat < south || lat > north) return false;
  return crossings(rings(district.border), lat).filter(x => x > lon).length % 2 === 1;
}

export function districtRasterMask(district, coordinates, width, height) {
  const [west, north] = coordinates[0];
  const [east, south] = coordinates[2];
  const mercator = lat => Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360));
  const top = mercator(north);
  const dy = (top - mercator(south)) / height;
  const x = lon => Math.max(0, Math.min(width, Math.ceil((lon - west) / (east - west) * width - 0.5)));
  const boundaries = rings(district.border);
  const mask = new Uint8Array(width * height);
  for (let row = 0; row < height; row++) {
    const lat = (2 * Math.atan(Math.exp(top - (row + 0.5) * dy)) - Math.PI / 2) * 180 / Math.PI;
    if (lat < district.bounds[1] || lat > district.bounds[3]) continue;
    const edges = crossings(boundaries, lat).sort((a, b) => a - b);
    for (let i = 0; i + 1 < edges.length; i += 2) {
      mask.fill(1, row * width + x(edges[i]), row * width + x(edges[i + 1]));
    }
  }
  return mask;
}
