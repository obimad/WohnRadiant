import { categories, configureCategories, formatNumber, formatTime, formatDistance, legendBins, swatchTextColor } from './categories.js';
import { createMap } from './map.js';
import {searchPlaces} from './places.js';

const $ = id => document.getElementById(id);
let selected = location.hash.slice(1) || 'hospital';
const familySelections = {};
const groupSelections = {};
let map;
let report;
let places = [];
let point;
let requestNumber = 0;
const deDate = value => new Date(value).toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' });

async function load(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Daten konnten nicht geladen werden (${response.status}).`);
  return response.json();
}

function selectCategory(category) {
  if (!categories[category]) return;
  selected = category;
  familySelections[categories[category].parent] = category;
  groupSelections[categories[category].group] = category;
  history.replaceState(null, '', `#${category}`);
  renderMenu();
  renderPresentation();
  $('map-context').textContent = categories[category].label;
  $('category-description').textContent = categories[category].description;
  if (report) {
    const count = report.categories[category];
    $('site-count').textContent = formatNumber(count.brandenburg);
    $('outside-count').textContent = `+ ${formatNumber(count.outside)} in Berlin / im Randgebiet`;
  }
  map?.selectCategory(category);
  if (map) {
    const missing = report.categories[category].total === 0;
    const sparseSpecialty = category.startsWith('hospital_');
    $('map-status').hidden = !missing && !sparseSpecialty;
    if (missing) $('map-status').textContent = 'Für diese Unterkategorie sind im OSM-Bestand keine ausreichend belegten Standorte erfasst.';
    else if (sparseSpecialty) $('map-status').textContent = 'Fachgebietsangaben in OSM sind stark lückenhaft. Die Karte zeigt nur ausdrücklich erfasste Angaben und keine vollständige Klinikversorgung.';
  }
  if (point && map) inspectPoint(point);
}

function renderMenu() {
  if (!report) return;
  const current = categories[selected];
  for (const button of document.querySelectorAll('[data-group]')) button.setAttribute('aria-pressed', String(button.dataset.group === current.group));
  $('category-options').replaceChildren();
  for (const [parent, family] of Object.entries(report.family_specs)) {
    if (family.group !== current.group) continue;
    const button = document.createElement('button');
    button.type = 'button'; button.className = `category${parent === current.parent ? ' active' : ''}`;
    button.dataset.family = parent; button.setAttribute('aria-pressed', String(parent === current.parent));
    const icon = document.createElement('span'); icon.className = 'category-icon';
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); const use = document.createElementNS(svg.namespaceURI, 'use'); use.setAttribute('href', `#i-${family.icon}`); svg.append(use); icon.append(svg); button.append(icon);
    const text = document.createElement('span'); const strong = document.createElement('strong'); strong.textContent = family.label; const small = document.createElement('small'); small.textContent = family.subtitle; text.append(strong, small); button.append(text);
    const arrow = document.createElementNS(svg.namespaceURI, 'svg'); arrow.classList.add('category-arrow'); const arrowUse = document.createElementNS(svg.namespaceURI, 'use'); arrowUse.setAttribute('href', '#i-arrow'); arrow.append(arrowUse); button.append(arrow);
    button.addEventListener('click', () => selectCategory(familySelections[parent] || Object.keys(categories).find(key => categories[key].parent === parent)));
    $('category-options').append(button);
  }
  const details = Object.entries(categories).filter(([, item]) => item.parent === current.parent);
  $('detail-menu').hidden = details.length < 2;
  $('category-detail').replaceChildren();
  for (const [key, item] of details) { const option = document.createElement('option'); option.value = key; option.textContent = `${item.label} · ${formatNumber(report.categories[key].brandenburg)}`; $('category-detail').append(option); }
  $('category-detail').value = selected;
}

function renderPresentation() {
  const distance = categories[selected].measure === 'distance';
  $('travel-icon').setAttribute('href', distance ? '#i-pin' : '#i-walk');
  $('travel-title').textContent = distance ? 'Entfernung im Wegenetz' : 'Unterwegs zu Fuß';
  $('travel-description').textContent = distance ? 'Kilometer · kurze Strecken in Metern' : 'Wegenetz · 4 km/h';
  $('map-measure-label').textContent = distance ? 'Entfernung' : 'Fußwegezeit';
  $('map').setAttribute('aria-label', distance ? 'Karte der modellierten Entfernungen' : 'Karte der geschätzten Fußwegezeiten');
  $('legend-title').textContent = distance ? 'Strecke zum nächsten Standort' : 'Zeit bis zum nächsten Standort';
  $('legend-unit').textContent = distance ? 'KM' : 'ZU FUSS';
  $('legend-footnote').textContent = distance ? 'Kilometer · erfasstes Wegenetz' : 'Minuten · modellierte Fußwegezeit';
  $('model-credit').textContent = distance ? 'Entfernung im vereinfachten Wegenetz' : 'Vereinfachtes Fußwegemodell';
  $('scope-note').textContent = categories[selected].group === 'medical' ? 'Erfasster Bestand. Keine Aussage über freie Termine oder konkrete Behandlungen.' : 'Erfasster Bestand. Keine Aussage über freie Plätze, Öffnungszeiten oder Zugtakt.';
  if (report) {
    const bins = legendBins(distance ? report.breaks_km : report.breaks_minutes);
    $('legend-classes').replaceChildren(...bins.map((bin, index) => {
      const li = document.createElement('li');
      const swatch = document.createElement('span'); swatch.className = 'legend-swatch'; swatch.style.backgroundColor = report.colors[index]; swatch.style.color = swatchTextColor(report.colors[index]); swatch.textContent = String(bin.number); swatch.setAttribute('aria-hidden', 'true');
      const range = document.createElement('span'); range.className = 'legend-range'; range.textContent = bin.label;
      li.setAttribute('aria-label', `Klasse ${bin.number}: ${bin.label.replace(' - <', ' bis unter ').replace('< ', 'unter ')} ${distance ? 'Kilometer' : 'Minuten'}`);
      li.append(swatch, range); return li;
    }));
  }
}

async function inspectPoint(selectedPoint) {
  const ownRequest = ++requestNumber;
  point = selectedPoint;
  map?.setPoint(point);
  $('point-card').hidden = false;
  $('map-instruction').hidden = true;
  $('point-title').textContent = 'Verbindung wird berechnet …';
  $('point-result').replaceChildren();
  map?.showRoute({ type: 'LineString', coordinates: [] });
  const params = new URLSearchParams({ lon: point.lng ?? point[0], lat: point.lat ?? point[1], category: selected });
  try {
    const response = await fetch(`/api/route?${params}`);
    const result = await response.json();
    if (ownRequest !== requestNumber) return;
    if (result.status !== 'ok') {
      $('point-title').textContent = 'Keine Modellverbindung';
      const message = document.createElement('p'); message.textContent = result.message; $('point-result').append(message);
      return;
    }
    const distance = categories[selected].measure === 'distance';
    $('point-title').textContent = categories[selected].parent === 'hospital' ? 'Nächstes erfasstes Krankenhaus' : 'Nächster erfasster Standort';
    const time = document.createElement('span'); time.className = 'route-value'; time.textContent = distance ? formatDistance(result.meters ?? result.km * 1000) : formatTime(result.minutes); $('point-result').append(time);
    const name = document.createElement('strong'); name.textContent = result.facility.name; $('point-result').append(name);
    const address = document.createElement('p'); address.textContent = [result.facility.street, result.facility.city].filter(Boolean).join(', ') || result.facility.region; $('point-result').append(address);
    const meta = document.createElement('p'); meta.className = 'route-meta'; meta.textContent = distance ? 'Modellierte Strecke im erfassten Wegenetz' : `${formatDistance(result.meters ?? result.km * 1000)} · zu Fuß bei 4 km/h`; $('point-result').append(meta);
    const note = document.createElement('p'); note.textContent = `Zu- und Abweg: ${result.connector_m + Math.round(result.destination_connector_m)} m als Luftlinie modelliert.`; $('point-result').append(note);
    map?.showRoute(result.geometry);
  } catch {
    if (ownRequest !== requestNumber) return;
    $('point-title').textContent = 'Punktberechnung nicht verfügbar';
    const note = document.createElement('p'); note.textContent = 'Bitte die Webseite mit Start-Brandenburg.ps1 öffnen. Die Heatmaps lassen sich auch ohne Punktberechnung betrachten.'; $('point-result').append(note);
  }
}

function renderMethod(facilities) {
  const container = $('method-content');
  container.replaceChildren();
  const paragraph = (text, className) => { const p = document.createElement('p'); p.textContent = text; if (className) p.className = className; container.append(p); };
  const heading = text => { const h = document.createElement('h3'); h.textContent = text; container.append(h); };
  paragraph('Krankenhäuser, Einkauf, Kitas, Schulen und Bahnhöfe zeigen die Entfernung im erfassten Wegenetz in Kilometern; kurze Punktverbindungen erscheinen in Metern. Arztpraxen zeigen weiterhin modellierte Fußwegezeiten bei 4 km/h. Das Netz ist für Fußzugang aufgebaut, die Entfernungen sind keine verifizierten Autofahrstrecken.', 'report-note');
  heading('Was haben wir tatsächlich gefunden?');
  const table = document.createElement('table');
  const tr = document.createElement('tr'); for (const label of ['Kategorie', 'Brandenburg', 'Berlin / Rand', 'Nicht angebunden']) { const th = document.createElement('th'); th.textContent = label; tr.append(th); } table.append(tr);
  for (const [key, category] of Object.entries(categories)) { const count = report.categories[key]; const row = document.createElement('tr'); for (const value of [category.label, count.brandenburg, count.outside, count.unconnected]) { const td = document.createElement('td'); td.textContent = typeof value === 'number' ? formatNumber(value) : value; row.append(td); } table.append(row); } container.append(table);
  const unknown = facilities.filter(r => r.categories.includes('unclassified')).length;
  paragraph(`${formatNumber(unknown)} weitere Arztstandorte haben keine ausreichend eindeutige Fachrichtung. Sie werden weder als Hausarzt- noch als Kinderarztpraxis gezählt. ${formatNumber(report.merged_duplicates)} räumlich nahe, gleichnamige Doppeleinträge mit übereinstimmender Kategorie wurden zusammengeführt.`);
  heading('Zusätzliche Krankenhausquelle');
  paragraph(`Das offene Krankenhaus-Adressverzeichnis des Landes wurde heruntergeladen und enthält ${report.registry.rows ?? 'unbekannt viele'} Einträge. Es enthält keine Koordinaten. Diese Adressen sind deshalb noch keine zusätzlichen, verifizierten Punkte in dieser Karte. Auch Träger und Einrichtungen müssen beim Abgleich unterschieden werden.`);
  paragraph('Für Vertragsarztpraxen existiert die öffentliche KVBB-Arztsuche. Ein freier Gesamtexport für diese Webseite ist bislang nicht nachgewiesen. Der OSM-Bestand ist daher ein offener Einstieg und kein vollständiges Arztregister.');
  heading('Untergruppen richtig lesen');
  paragraph('Krankenhaus-Fachgebiete beruhen nur auf ausdrücklich erfassten Fachrichtungs-Tags. Wenige oder keine Treffer zeigen eine Lücke dieser Quelle, nicht das Fehlen einer Fachabteilung. Orthopädie oder Unfallchirurgie allein belegt keine Schulteroperation. Für belastbare konkrete Behandlungsangebote sind zusätzliche Klinik- und Qualitätsberichtsdaten nötig.');
  paragraph('Grundschulen werden anhand einer ausgewiesenen Schulform, der ISCED-Primarstufe 1 oder einer ausdrücklichen Grundschulbezeichnung zugeordnet. Gymnasien brauchen eine ausdrückliche Schulform oder Bezeichnung; eine Oberstufe allein reicht nicht. Schulen mit mehreren Bildungsstufen können in mehreren Ansichten vorkommen. Bahnhöfe umfassen Eisenbahn und S-Bahn. Reine U-Bahnstationen, explizite Spielbahnen und ausdrücklich touristisch gekennzeichnete Stationen werden ausgeschlossen; Fahrpläne und regelmäßige Bedienung wurden noch nicht abgeglichen.');
  heading('So entsteht die Fläche');
  paragraph('Die Karte verwendet die Blau-Gelb-Skala Cividis mit ansteigender Helligkeit. Die sieben Klassen sind nummeriert und mit Wertebereichen beschriftet. Schraffierte Bereiche kennzeichnen fehlende Berechnungen. Ein Kartenpunkt oder die Schaltfläche Kartenmitte prüfen liefert den Zahlenwert; die Bedienung verlässt sich damit nicht allein auf Farben.');
  paragraph(`${formatNumber(report.grid.valid_cells)} Rastermittelpunkte in Brandenburg werden in einem 1-km-Raster berechnet. Alle Ziele einer Kategorie gehen gemeinsam in die Suche nach dem kürzesten modellierten Weg ein. Die Zeitflächen sind vorberechnet; ein Themenwechsel löst keine neue Brandenburg-Berechnung aus. Kartenklicks werden separat vom ausgewählten Punkt berechnet.`);
  paragraph('Die Farbklassen entsprechen 1, 2, 4, 8, 16 und 24 km. Bei Arztpraxen sind dieselben Weglängen als 15, 30, 60, 120, 240 und 360 Gehminuten dargestellt. Schraffierte Flächen bedeuten: kein erreichbares belegtes Ziel im erfassten Netz oder mehr als 700 m bis zum nächsten berücksichtigten Netzknoten. Das ist kein Nachweis fehlender Angebote.');
  heading('Grenzen des ersten Modells');
  const list = document.createElement('ul'); for (const text of report.limitations) { const item = document.createElement('li'); item.textContent = text; list.append(item); } container.append(list);
  heading('Datenstand und Quellen');
  paragraph(`OSM-Datenstand: ${deDate(report.osm_timestamp || report.retrieved_at)}. Berechnung: ${deDate(report.built_at)}. ${formatNumber(report.network_nodes)} Netzknoten und ${formatNumber(report.directed_edges)} gerichtete Verbindungen. Quellen und Fachrichtungszuordnung sind getrennt von der Kartendarstellung gespeichert.`);
  const links = [['Geofabrik: Brandenburg mit Berlin', 'https://download.geofabrik.de/europe/germany/brandenburg.html'], ['Krankenhaus-Adressverzeichnis des Landes', 'https://www.govdata.de/suche/daten/krankenhauser-kliniken-und-deren-trager94fd8'], ['KVBB-Arztsuche', 'https://arztsuche.kvbb.de/'], ['OpenStreetMap: Lizenz und Namensnennung', 'https://www.openstreetmap.org/copyright']];
  const ul = document.createElement('ul'); for (const [label, href] of links) { const item = document.createElement('li'); const a = document.createElement('a'); a.textContent = label; a.href = href; a.target = '_blank'; a.rel = 'noreferrer'; item.append(a); ul.append(item); } container.append(ul);
  const download = document.createElement('a'); download.className = 'download'; download.href = 'data/report.json'; download.download = 'Brandenburg-Datenbericht.json'; download.textContent = 'Vollständigen Datenbericht herunterladen ↓'; container.append(download);
}

function setupSearch() {
  const input = $('search');
  let results = [];
  const normalize = text => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const close = () => { $('search-results').hidden = true; input.setAttribute('aria-expanded', 'false'); };
  const choose = place => { input.value = place.name; map?.flyTo(place); close(); };
  input.addEventListener('input', () => {
    const query = normalize(input.value.trim());
    const box = $('search-results'); box.replaceChildren();
    if (query.length < 2) { close(); return; }
    results = searchPlaces(places,input.value.trim());
    if (!results.length) { const empty = document.createElement('div'); empty.className = 'search-empty'; empty.textContent = 'Kein erfasster Ort gefunden. Du kannst direkt auf die Karte klicken.'; box.append(empty); }
    for (const place of results) { const button = document.createElement('button'); button.className = 'search-result'; button.type = 'button'; const name = document.createElement('span'); name.textContent = place.name; button.append(name); const postcode = document.createElement('small'); postcode.textContent = place.postcode || ''; button.append(postcode); button.addEventListener('click', () => choose(place)); box.append(button); }
    box.hidden = false; input.setAttribute('aria-expanded', 'true');
  });
  input.addEventListener('keydown', event => { if (event.key === 'Enter' && results[0]) { event.preventDefault(); choose(results[0]); } if (event.key === 'Escape') close(); });
  document.addEventListener('click', event => { if (!event.target.closest('.map-search')) close(); });
}

for (const button of document.querySelectorAll('[data-group]')) button.addEventListener('click', () => {
  if (!report) return;
  selectCategory(groupSelections[button.dataset.group] || Object.keys(categories).find(key => categories[key].group === button.dataset.group));
});
$('category-detail').addEventListener('change', event => selectCategory(event.target.value));
$('check-center').addEventListener('click', () => { if (map) inspectPoint(map.center()); });
$('opacity').addEventListener('input', event => { $('opacity-output').textContent = `${event.target.value} %`; map?.setOpacity(Number(event.target.value) / 100); });
$('show-sites').addEventListener('change', event => map?.showSites(event.target.checked));
$('reset-view').addEventListener('click', () => { map?.home(); $('search').value = ''; $('search-results').hidden = true; $('search').setAttribute('aria-expanded', 'false'); });
$('point-close').addEventListener('click', () => { ++requestNumber; point = undefined; map?.clearPoint(); $('point-card').hidden = true; $('map-instruction').hidden = false; });
$('method-open').addEventListener('click', () => $('method-dialog').showModal());
$('method-close').addEventListener('click', () => $('method-dialog').close());
$('method-dialog').addEventListener('click', event => { if (event.target === $('method-dialog')) { const box = event.target.getBoundingClientRect(); if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) event.target.close(); } });

async function start() {
  try {
    const [dataReport, facilities, placeData] = await Promise.all([load('data/report.json'), load('data/facilities.json'), load('data/places.json')]);
    report = dataReport; places = [...placeData];
    configureCategories(report.category_specs);
    if (!categories[selected]) selected = 'hospital';
    // Add postal codes from facilities only when a corresponding city and position are known.
    const known = new Set(places.map(p => `${p.name}|${p.postcode}`));
    for (const facility of facilities) { const key = `${facility.city}|${facility.postcode}`; if (facility.city && facility.postcode && !known.has(key)) { places.push({ name: facility.city,kind:'address_city',postcode: facility.postcode, lon: facility.lon, lat: facility.lat }); known.add(key); } }
    $('data-date').textContent = `OSM-Datenstand ${deDate(report.osm_timestamp || report.retrieved_at)}`;
    renderMethod(facilities); setupSearch(); selectCategory(selected);
    map = await createMap({ report, facilities, places:placeData, onPoint: inspectPoint, onReady: () => { $('map-status').hidden = true; } });
    map.selectCategory(selected);
    map.setOpacity(Number($('opacity').value) / 100);
    map.showSites($('show-sites').checked);
    $('check-center').disabled = false;
    selectCategory(selected);
  } catch (error) {
    $('map-status').textContent = `${error.message} Bitte den lokalen Server verwenden und die Seite neu laden.`;
    $('map-status').classList.add('error-note');
    console.error(error);
  }
}
start();
