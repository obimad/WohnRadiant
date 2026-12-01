export async function loadPacked(url, signal, priority = 'auto') {
  const response = await fetch(url, {signal, priority});
  if (!response.ok) throw new Error(`Kartendaten konnten nicht geladen werden (${response.status}).`);
  const contents = response.body.pipeThrough(new DecompressionStream('gzip'));
  return new Response(contents).json();
}

export function roadsForView(keys, bounds) {
  const [west, south, east, north] = bounds.map(value => Math.floor(value * 4));
  return keys.filter(key => {
    const [x, y] = key.split('-').map(Number);
    return x >= west && x <= east && y >= south && y <= north;
  });
}

export function joinRoads(tiles) {
  const lines = new Map();
  for (const tile of tiles) {
    for (const row of tile.features) {
      for (const line of row.geometry.coordinates) lines.set(JSON.stringify(line), line);
    }
  }
  const values = [...lines.values()];
  const features = [];
  for (let i = 0; i < values.length; i += 500) {
    features.push({type:'Feature', properties:{}, geometry:{type:'MultiLineString',coordinates:values.slice(i,i+500)}});
  }
  return {type:'FeatureCollection', features};
}
