import { categories, configureCategories, formatNumber, formatDistance, legendBins, swatchTextColor } from './categories.js';
import { createMap } from './map.js?v=20261201-schnelle-karte';
import {searchPlaces} from './places.js?v=20261201-standortpunkte';
import {evaluateCell,composeHeatmap} from './comparison.js?v=20261201-schnelle-karte';
import {staticGrid,staticPoint} from './static-grid.js?v=20261201-schnelle-karte';
import {districtRasterMask,inDistrict,intersectBounds} from './districts.js';
import {loadPacked} from './display-data.js';

const $ = id => document.getElementById(id);
let selected = location.hash.slice(1) || 'hospital';
if (selected === 'rail') selected = 'rail_station';
const familySelections = {};
const groupSelections = {};
let manifest,activeRegion='',regionRoot='',regionAbort,regionGeneration=0,compareAbort;
let fineAbort,fineTimer,fineSequence=0,coarseComparisonText='';
let staticMode=false;
let regionFacilities=[];
let displayRoot='',facilitiesAbort,facilitySelection='';
let districts=[],district,regionPlaces=[],districtRoot='',districtAbort;
const chosen=new Map([['primary_school',3],['gp',5]]);
let map;
let report;
let places = [];
let point;
let requestNumber = 0;
const deDate = value => new Date(value).toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' });

async function load(url,signal) {
  const response = await fetch(url,{signal});
  if (!response.ok) throw new Error(`Daten konnten nicht geladen werden (${response.status}).`);
  return response.json();
}

async function showRegionFacilities(ids) {
  if(!displayRoot||!map)return;
  const key=[...ids].sort().join(',');
  if(key===facilitySelection)return;
  facilitySelection=key;
  facilitiesAbort?.abort();
  const controller=new AbortController();facilitiesAbort=controller;
  const current=map;
  regionFacilities=[];current.setFacilities([]);
  $('map').dataset.markersReady='false';
  try{
    const groups=await Promise.all(ids.map(id=>loadPacked(`${displayRoot}points/${id}.bin`,controller.signal)));
    if(controller.signal.aborted||current!==map)return;
    regionFacilities=[...new Map(groups.flatMap(rows=>rows.map(row=>[row.id,row]))).values()];
    current.setFacilities(regionFacilities);
    $('map').dataset.markersReady='true';
    renderCuisine();
  }catch(error){
    if(controller.signal.aborted||current!==map)return;
    facilitySelection='';$('map-status').hidden=false;
    $('map-status').textContent='Die Standortpunkte konnten nicht geladen werden.';
  }
}

function selectCategory(category) {
  if(!activeRegion)return;
  if (!categories[category]) return;
  selected = category;
  familySelections[categories[category].parent] = category;
  groupSelections[categories[category].group] = category;
  updateUrl();
  renderMenu();
  renderPresentation();
  if(!comparisonMode())$('map-context').textContent = categories[category].label;
  $('category-description').textContent = categories[category].description;
  if (report) {
    const count = report.categories[category];
    $('site-count').textContent = formatNumber(count.in_region ?? count.brandenburg);
    $('outside-count').textContent = `+ ${formatNumber(count.outside)} im dargestellten Randgebiet`;
    $('coverage-note').textContent=`Berechenbar an ${formatNumber(Math.round(count.computed_cells/report.grid.valid_cells*1000)/10)} % der 1-km-Rasterpunkte im Land. Schraffur: keine Modellverbindung, keine Aussage über fehlende Angebote.`;
  }
  if(!comparisonMode()&&map){map.selectCategory(category);map.showSites($('show-sites').checked);showRegionFacilities([category]);}
  if (map) {
    const missing = report.categories[category].total === 0;
    const sparseSpecialty = category.startsWith('hospital_');
    $('map-status').hidden = !missing && !sparseSpecialty;
    if (missing) $('map-status').textContent = 'Für diese Unterkategorie sind im OSM-Bestand keine ausreichend belegten Standorte erfasst.';
    else if (sparseSpecialty) $('map-status').textContent = 'Fachgebietsangaben in OSM sind stark lückenhaft. Die Karte zeigt nur ausdrücklich erfasste Angaben und keine vollständige Klinikversorgung.';
  }
  if(comparisonMode())recomputeComparison();
  if (point && map) inspectPoint(point);
  if(!comparisonMode())scheduleFine();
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
    button.addEventListener('click', () => selectCategory(familySelections[parent] || family.default || Object.keys(categories).find(key => categories[key].parent === parent)));
    $('category-options').append(button);
  }
  const details = Object.entries(categories).filter(([, item]) => item.parent === current.parent);
  $('detail-menu').hidden = details.length < 2;
  $('category-detail').replaceChildren();
  for (const [key, item] of details) { const option = document.createElement('option'); option.value = key; option.textContent = `${item.label} · ${formatNumber(report.categories[key].in_region??report.categories[key].brandenburg)}`; $('category-detail').append(option); }
  $('category-detail').value = selected;
  renderCuisine();
}

function renderCuisine(){
  const control=$('cuisine-options');control.hidden=comparisonMode()||categories[selected].parent!=='restaurant';
  if(control.hidden){$('cuisine-filter').value='';map?.setCuisineFilter('');return;}
  const previous=$('cuisine-filter').value;
  const rows=regionFacilities.filter(row=>row.categories.includes(selected));
  const values=[...new Set(rows.flatMap(row=>(row.cuisine||'').split(';').map(value=>value.trim()).filter(Boolean)))].sort((a,b)=>a.localeCompare(b,'de'));
  const all=document.createElement('option');all.value='';all.textContent='Alle Küchenrichtungen';$('cuisine-filter').replaceChildren(all);
  for(const value of values){const option=document.createElement('option');option.value=value;option.textContent=value.replaceAll('_',' ');$('cuisine-filter').append(option);}
  $('cuisine-filter').value=values.includes(previous)?previous:'';applyCuisine();
}
function applyCuisine(){
  const value=$('cuisine-filter').value;map?.setCuisineFilter(value);
  const count=regionFacilities.filter(row=>row.categories.includes(selected)&&(!value||(row.cuisine||'').split(';').map(s=>s.trim()).includes(value))).length;
  $('cuisine-count').textContent=`${formatNumber(count)} Standortpunkte im geladenen Kartengebiet. Der Küchenfilter betrifft die Punkte; die Heatmap zeigt weiterhin die gewählte Angebotsart.`;
}

function renderPresentation() {
  document.querySelector('.data-summary').hidden=comparisonMode();
  if(comparisonMode()){renderComparisonLegend();return;}
  $('travel-icon').setAttribute('href','#i-pin');
  $('travel-title').textContent = 'Entfernung im Wegenetz';
  $('travel-description').textContent = 'Kilometer · kurze Strecken in Metern';
  $('map-measure-label').textContent = 'Entfernung';
  $('map').setAttribute('aria-label','Karte der modellierten Entfernungen');
  $('legend-title').textContent = 'Strecke zum nächsten Standort';
  $('legend-unit').textContent = 'KM';
  $('legend-footnote').textContent = 'Kilometer · erfasstes Wegenetz';
  $('model-credit').textContent = 'Entfernung im vereinfachten Wegenetz';
  document.querySelector('.legend-direction').textContent='Dunkelblau: kurze Wege · Hellgelb: weite Wege';
  $('scope-note').textContent = categories[selected].group === 'medical' ? 'OSM ist hier unvollständig. Fehlende Standorte können Entfernungen überschätzen. Keine Aussage über Termine oder konkrete Behandlungen.' : 'Erfasster Bestand. Keine Aussage über freie Plätze, Öffnungszeiten oder Zugtakt.';
  if (report) {
    const bins = legendBins(report.breaks_km);
    $('legend-classes').replaceChildren(...bins.map((bin, index) => {
      const li = document.createElement('li');
      const swatch = document.createElement('span'); swatch.className = 'legend-swatch'; swatch.style.backgroundColor = report.colors[index]; swatch.style.color = swatchTextColor(report.colors[index]); swatch.textContent = String(bin.number); swatch.setAttribute('aria-hidden', 'true');
      const range = document.createElement('span'); range.className = 'legend-range'; range.textContent = bin.label;
      li.setAttribute('aria-label', `Klasse ${bin.number}: ${bin.label.replace(' - <', ' bis unter ').replace('< ', 'unter ')} Kilometer`);
      li.append(swatch, range); return li;
    }));
  }
}

async function inspectPoint(selectedPoint) {
  if(!activeRegion)return;
  if(district&&!inDistrict(district,selectedPoint.lng??selectedPoint[0],selectedPoint.lat??selectedPoint[1])){
    ++requestNumber;point=undefined;map?.clearPoint();
    $('point-card').hidden=false;$('point-title').textContent='Punkt liegt außerhalb des gewählten Kreises';
    $('point-result').textContent='Wähle einen Punkt innerhalb der umrandeten Fläche.';
    return;
  }
  const ownRequest = ++requestNumber;
  point = selectedPoint;
  map?.setPoint(point);
  $('point-card').hidden = false;
  $('map-instruction').hidden = true;
  $('point-title').textContent = 'Verbindung wird berechnet …';
  $('point-result').replaceChildren();
  map?.showRoute({ type: 'LineString', coordinates: [] });
  if(comparisonMode())return inspectComparisonPoint(selectedPoint,ownRequest);
  const params = new URLSearchParams({ lon: point.lng ?? point[0], lat: point.lat ?? point[1], category: selected,region:activeRegion });
  try {
    const result = staticMode?await staticPoint({region:activeRegion,category:selected,lon:Number(params.get('lon')),lat:Number(params.get('lat'))}):await load(`/api/route?${params}`);
    if (ownRequest !== requestNumber) return;
    if (result.status !== 'ok') {
      $('point-title').textContent = 'Keine Modellverbindung';
      const message = document.createElement('p'); message.textContent = result.message; $('point-result').append(message);
      return;
    }
    $('point-title').textContent = categories[selected].parent === 'hospital' ? 'Nächstes erfasstes Krankenhaus' : 'Nächster erfasster Standort';
    const value = document.createElement('span'); value.className = 'route-value'; value.textContent = formatDistance(result.meters ?? result.km * 1000); $('point-result').append(value);
    if(result.raster){
      $('point-title').textContent='Rasterbasierte Entfernung';
      const note=document.createElement('p');note.textContent=`${categories[selected].label}: Modellwert aus der 100-m-Rasterzelle am gewählten Punkt. Keine genaue Weglinie oder adressgenaue Entfernung.`;$('point-result').append(note);return;
    }
    const name = document.createElement('strong'); name.textContent = result.facility.name; $('point-result').append(name);
    const address = document.createElement('p'); address.textContent = [result.facility.street, result.facility.city].filter(Boolean).join(', ') || result.facility.region; $('point-result').append(address);
    if (result.facility.verification_url?.startsWith('https://')) {
      const source = document.createElement('a');
      source.href = result.facility.verification_url;
      source.target = '_blank';
      source.rel = 'noreferrer';
      source.textContent = 'Geprüfte Quelle zum Standort ↗';
      $('point-result').append(source);
    }
    const meta = document.createElement('p'); meta.className = 'route-meta'; meta.textContent = 'Modellierte Strecke im erfassten Wegenetz'; $('point-result').append(meta);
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
  paragraph('Alle Einzelansichten zeigen Entfernungen im erfassten Wegenetz in Kilometern; kurze Punktverbindungen erscheinen in Metern. Das gilt auch für Haus-, Kinder-, Zahn- und Fachärzte. Das Netz ist für Fußzugang aufgebaut, die Entfernungen sind keine verifizierten Autofahrstrecken.', 'report-note');
  heading('Was haben wir tatsächlich gefunden?');
  const table = document.createElement('table');
  const tr = document.createElement('tr'); for (const label of ['Kategorie', report.region_name, 'Randgebiet', 'Nicht angebunden']) { const th = document.createElement('th'); th.textContent = label; tr.append(th); } table.append(tr);
  for (const [key, category] of Object.entries(categories)) { const count = report.categories[key]; const row = document.createElement('tr'); for (const value of [category.label, count.in_region??count.brandenburg, count.outside, count.unconnected]) { const td = document.createElement('td'); td.textContent = typeof value === 'number' ? formatNumber(value) : value; row.append(td); } table.append(row); } container.append(table);
  const unknown = report.unclassified_count??facilities.filter(r => r.categories.includes('unclassified')).length;
  paragraph(`${formatNumber(unknown)} weitere Arztstandorte haben keine ausreichend eindeutige Fachrichtung. Sie werden weder als Hausarzt- noch als Kinderarztpraxis gezählt. ${formatNumber(report.merged_duplicates)} räumlich nahe, gleichnamige Doppeleinträge mit übereinstimmender Kategorie wurden zusammengeführt.`);
  heading('Zusätzliche Krankenhausquelle');
  const registry=document.createElement('p'),registryLink=document.createElement('a');registryLink.href='datenpruefung.html';registryLink.target='_blank';registryLink.textContent='Amtlichen Krankenhausabgleich öffnen ↗';registry.append(registryLink);container.append(registry);
  paragraph('Der separate Namens- und Adressabgleich verwendet das amtliche Krankenhausverzeichnis zum 31.12.2024. Einzelne geprüfte Betreiberangaben ergänzen die OSM-Daten. Die Quellen stehen am Standort. Offene Zuordnungen und unterschiedliche Bezugsjahre bleiben sichtbar.');
  heading('Untergruppen richtig lesen');
  paragraph('Die Fachgebiete werden aus OSM und einzeln geprüften Klinikquellen übernommen. Die Erfassung ist lückenhaft. Für konkrete Behandlungsangebote und Termine gelten die Angaben der Einrichtung.');
  paragraph('Grundschulen werden anhand einer ausgewiesenen Schulform, der ISCED-Primarstufe 1 oder einer ausdrücklichen Grundschulbezeichnung zugeordnet. Gymnasien brauchen eine ausdrückliche Schulform oder Bezeichnung; eine Oberstufe allein reicht nicht. Schulen mit mehreren Bildungsstufen können in mehreren Ansichten vorkommen. Bahnhöfe umfassen Eisenbahn und S-Bahn. Reine U-Bahnstationen, explizite Spielbahnen und ausdrücklich touristisch gekennzeichnete Stationen werden ausgeschlossen; Fahrpläne und regelmäßige Bedienung wurden noch nicht abgeglichen.');
  heading('So entsteht die Fläche');
  paragraph('Die Karte verwendet die Blau-Gelb-Skala Cividis mit ansteigender Helligkeit. Die sieben Klassen sind nummeriert und mit Wertebereichen beschriftet. Schraffierte Bereiche kennzeichnen fehlende Berechnungen. Ein Kartenpunkt oder die Schaltfläche Kartenmitte prüfen liefert den Zahlenwert; die Bedienung verlässt sich damit nicht allein auf Farben.');
  const step=report.grid.step_m/1000;
  paragraph(`${formatNumber(report.grid.valid_cells)} Rastermittelpunkte in ${report.region_name} werden in einem ${step} × ${step}-km-Raster berechnet. Deutschland zeigt eine grobe 4-km-Übersicht; nach Landesauswahl wird das 1-km-Paket geladen. Ab Zoomstufe 11 wird ein 100 × 100-m-Raster für den sichtbaren Ausschnitt berechnet, auch im kombinierten Vergleich. Die feinere Rasterung erhöht die Zahl der Stichproben, nicht die Genauigkeit des Wegenetzes oder die Vollständigkeit der Ziele. Das Wegenetz und die Ziele werden deutschlandweit gemeinsam berechnet, damit Landesgrenzen keine künstlichen Versorgungslücken erzeugen. Einzelne Punktabfragen stehen in den Landesansichten zur Verfügung.`);
  paragraph('Die Farbklassen entsprechen in allen Einzelansichten 1, 2, 4, 8, 16 und 24 km. Schraffierte Flächen bedeuten: kein erreichbares belegtes Ziel im erfassten Netz oder mehr als 700 m bis zum nächsten berücksichtigten Netzknoten. Das ist kein Nachweis fehlender Angebote.');
  if (report.access_model) {
    paragraph(`Bei einem isolierten Wegstück berücksichtigt das Modell einen weiteren Anschluss an das zusammenhängende Netz innerhalb von ${report.access_model.additional_approach_limit_m} m. Die Verbindung wird als Luftlinie mitgerechnet.`);
  }
  heading('Grenzen des ersten Modells');
  const list = document.createElement('ul'); for (const text of report.limitations) { const item = document.createElement('li'); item.textContent = text; list.append(item); } container.append(list);
  heading('Energie und Umfeld');
  paragraph('Windparks, einzelne Windräder und Solarparks können zusätzlich eingeblendet werden. OSM-Parkrelationen werden soweit möglich ihren Anlagen zugeordnet; verbleibende Windräder sind als Einzelanlagen gekennzeichnet. Dach-PV wird nicht systematisch dargestellt. Die Lageinformation belegt keine Sichtbarkeit, Lärmwirkung oder Wohnqualität und verändert den kombinierten Erreichbarkeitswert nicht.');
  heading('Datenstand und Quellen');
  paragraph(`OSM-Datenstand: ${deDate(report.osm_timestamp || report.retrieved_at)}. Berechnung: ${deDate(report.built_at)}. ${formatNumber(report.network_nodes)} Netzknoten und ${formatNumber(report.directed_edges)} gerichtete Verbindungen. Quellen und Fachrichtungszuordnung sind getrennt von der Kartendarstellung gespeichert.`);
  heading('Kombinierte Erreichbarkeit');
  paragraph('Jedes ausgewählte Angebot erhält eine maximale Entfernung in Kilometern. Standard ist eine UND-Verknüpfung; gewählte Schulformen können alternativ eine ODER-Gruppe bilden. Der Ergebniswert ist die größte ausgeschöpfte Grenze. Bis 100 Prozent sind alle Grenzen erfüllt. Fehlende Berechnungen bleiben schraffiert. Angezeigte Anteile beziehen sich auf ausgewertete Kartenrasterpunkte, nicht auf Einwohner oder einen Qualitätsindex.');
  const links = [['Geofabrik: Deutschland', 'https://download.geofabrik.de/europe/germany.html'], ['G-BA: Krankenhaus-Qualitätsberichte', 'https://www.g-ba.de/themen/qualitaetssicherung/datenerhebung-zur-qualitaetssicherung/datenerhebung-qualitaetsbericht/'], ['OpenStreetMap: Lizenz und Namensnennung', 'https://www.openstreetmap.org/copyright']];
  const ul = document.createElement('ul'); for (const [label, href] of links) { const item = document.createElement('li'); const a = document.createElement('a'); a.textContent = label; a.href = href; a.target = '_blank'; a.rel = 'noreferrer'; item.append(a); ul.append(item); } container.append(ul);
  const download = document.createElement('a'); download.className = 'download'; download.href = `${regionRoot}report.json`; download.download = `${activeRegion||'DE'}-Datenbericht.json`; download.textContent = 'Vollständigen Datenbericht herunterladen ↓'; container.append(download);
}

function setupSearch() {
  const input = $('search');
  let results = [];
  const normalize = text => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const close = () => { $('search-results').hidden = true; input.setAttribute('aria-expanded', 'false'); };
  const choose = place => { input.value = place.name; map?.flyTo(place); close(); };
  input.oninput=() => {
    const query = normalize(input.value.trim());
    const box = $('search-results'); box.replaceChildren();
    if (query.length < 2) { close(); return; }
    results = searchPlaces(places,input.value.trim());
    if (!results.length) { const empty = document.createElement('div'); empty.className = 'search-empty'; empty.textContent = 'Kein erfasster Ort gefunden. Du kannst direkt auf die Karte klicken.'; box.append(empty); }
    for (const place of results) { const button = document.createElement('button'); button.className = 'search-result'; button.type = 'button'; const name = document.createElement('span'); name.textContent = place.name; button.append(name); const postcode = document.createElement('small'); postcode.textContent = place.postcode || ''; button.append(postcode); button.addEventListener('click', () => choose(place)); box.append(button); }
    box.hidden = false; input.setAttribute('aria-expanded', 'true');
  };
  input.onkeydown=event => { if (event.key === 'Enter' && results[0]) { event.preventDefault(); choose(results[0]); } if (event.key === 'Escape') close(); };
}

function renderPopulation(){
  $('map-context').textContent='Bevölkerungsdichte';$('map-measure-label').textContent='Einw./km²';
  $('map').setAttribute('aria-label','Deutschlandkarte der Bevölkerungsdichte am 15. Mai 2022');
  $('legend-title').textContent='Einwohner je Quadratkilometer';$('legend-unit').textContent='EINW./KM²';
  $('legend-classes').replaceChildren(...legendBins(report.breaks_density).map((bin,index)=>{
    const li=document.createElement('li'),swatch=document.createElement('span'),range=document.createElement('span');
    swatch.className='legend-swatch';swatch.style.backgroundColor=report.colors[index];swatch.style.color=swatchTextColor(report.colors[index]);swatch.textContent=String(index+1);swatch.setAttribute('aria-hidden','true');
    range.className='legend-range';range.textContent=bin.label;li.setAttribute('aria-label',`Klasse ${index+1}: ${bin.label} Einwohner je Quadratkilometer`);li.append(swatch,range);return li;
  }));
  document.querySelector('.legend-direction').textContent='Dunkelblau: dicht besiedelt · Hellgelb: dünn besiedelt';
  $('legend-footnote').textContent='Zensus · 15.05.2022 · 4 × 4-km-Raster';
  $('model-credit').textContent='Bevölkerungsdichte am 15.05.2022';
  const root=$('method-content');root.replaceChildren();
  const heading=document.createElement('h3');heading.textContent='Bevölkerungsdichte – Zensus 2022';root.append(heading);
  for(const text of ['Quelle: Statistische Ämter des Bundes und der Länder, Bevölkerungszahlen in Gitterzellen, Stichtag 15. Mai 2022. Die Karte zeigt keine aktuellen Einwohnerzahlen.','Die veröffentlichten 1 × 1-km-Werte in EPSG:3035 werden zu 4 × 4-km-Zellen summiert und durch 16 km² geteilt. Die nummerierte Blau-Gelb-Legende zeigt Einwohner je Quadratkilometer.','Nach Auswahl eines Bundeslands werden die Versorgungsangebote, die Ortssuche und der kombinierte Vergleich im 1-km-Raster freigeschaltet.',...report.limitations]){const p=document.createElement('p');p.textContent=text;root.append(p);}
  for(const [text,href]of [['Zensusdaten und Quelle',report.source_page],['Datenlizenz Deutschland – Namensnennung 2.0',report.license_url],['Verwendeter Datenbericht',`${regionRoot}report.json`]]){const p=document.createElement('p'),a=document.createElement('a');a.textContent=text;a.href=href;a.target='_blank';a.rel='noreferrer';p.append(a);root.append(p);}
}

function comparisonMode(){return $('comparison-mode').checked;}
function criteria(){return [...chosen].map(([id,km])=>({id,km})).filter(row=>categories[row.id]);}
function updateUrl(){const url=new URL(location.href);if(activeRegion)url.searchParams.set('land',activeRegion);else url.searchParams.delete('land');if(district)url.searchParams.set('kreis',district.id);else url.searchParams.delete('kreis');url.hash=activeRegion?selected:'';history.replaceState(null,'',url);}

function setDistrictStatus(message=''){
  const status=$('district-status');
  if(status){status.textContent=message;status.hidden=!message;}
}

async function selectDistrict(id){
  if(!map)return;
  districtAbort?.abort();
  const controller=new AbortController();districtAbort=controller;
  const current=map;
  const option=districts.find(entry=>entry.id===id);
  setDistrictStatus();
  if(option&&districtRoot){
    setDistrictStatus('Gebietsgrenze wird geladen …');
    try{
      const selected=await load(`${districtRoot}${encodeURIComponent(option.id)}.json`,controller.signal);
      if(controller.signal.aborted||current!==map)return;
      if(selected.id!==option.id)throw new Error('Unpassende Gebietsgrenze.');
      district=selected;
    }catch(error){
      if(controller.signal.aborted||current!==map)return;
      $('district-select').value=district?.id??'';
      setDistrictStatus('Die Gebietsgrenze konnte nicht geladen werden. Bitte erneut auswählen.');
      updateUrl();return;
    }
  }else district=option;
  setDistrictStatus();
  $('district-select').value=district?.id??'';
  places=district?regionPlaces.filter(place=>inDistrict(district,place.lon,place.lat)):regionPlaces;
  const search=$('search');search.value='';search.setAttribute('aria-expanded','false');
  $('search-results').hidden=true;
  ++requestNumber;point=undefined;map.clearPoint();$('point-card').hidden=true;$('map-instruction').hidden=false;
  map.setDistrict(district,places);updateUrl();
  if(comparisonMode())recomputeComparison();else scheduleFine();
}

function comparisonSummary(result,area){
  if(!result.cellCount)return `${area}: keine Rasterpunkte in der Auswahl. Zoome für feinere Werte hinein.`;
  return `${area}: ${formatNumber(Math.round(result.matchedPercent))} % der berechenbaren Kartenrasterpunkte erfüllen die Grenzen. ${formatNumber(Math.round(result.unknownPercent))} % bleiben ohne vollständige Berechnung.`;
}

function renderCriteria(){
  const root=$('comparison-criteria');root.replaceChildren();
  for(const [group,title]of Object.entries(report.group_specs)){
    const heading=document.createElement('h3');heading.textContent=title;root.append(heading);
    for(const [familyId,family]of Object.entries(report.family_specs)){
      if(family.group!==group)continue;
      const details=document.createElement('details');details.className='criterion-family';
      const summary=document.createElement('summary');summary.textContent=family.label;details.append(summary);
      const entries=Object.entries(categories).filter(([,spec])=>spec.parent===familyId);
      details.open=entries.some(([id])=>chosen.has(id));
      for(const [id,spec]of entries){
      const row=document.createElement('div');row.className='criterion-row';
      const check=document.createElement('input');check.type='checkbox';check.id=`criterion-${id}`;check.checked=chosen.has(id);check.setAttribute('aria-label',spec.label);
      const label=document.createElement('label');label.htmlFor=check.id;label.textContent=spec.label;
      const limit=document.createElement('input');limit.type='number';limit.min='.1';limit.max='1000';limit.step='any';limit.value=String(chosen.get(id)??(spec.parent==='hospital'?20:5));limit.disabled=!check.checked;limit.setAttribute('aria-label',`Maximale Entfernung ${spec.label} in Kilometern`);
      const unit=document.createElement('span');unit.textContent='km';
      check.addEventListener('change',()=>{limit.disabled=!check.checked;if(check.checked)chosen.set(id,Number(limit.value));else chosen.delete(id);recomputeComparison();if(point)inspectPoint(point);});
      limit.addEventListener('change',()=>{if(!limit.validity.valid){$('comparison-result').textContent='Bitte einen gültigen Grenzwert größer null eingeben.';return;}chosen.set(id,Number(limit.value));recomputeComparison();if(point)inspectPoint(point);});
      row.append(check,label,limit,unit);details.append(row);
      }
      root.append(details);
    }
  }
}

function renderComparisonLegend(){
  $('travel-title').textContent='Kombinierte Erreichbarkeit';$('travel-description').textContent='Alle gewählten Grenzen müssen passen';$('travel-icon').setAttribute('href','#i-pin');
  $('map-context').textContent='Kombinierte Erreichbarkeit';$('map-measure-label').textContent='Schnittmenge';$('legend-title').textContent='Ausgeschöpfte Entfernungsgrenzen';$('legend-unit').textContent='PROZENT';
  const labels=['bis 25','25 - 50','50 - 75','75 - 100','100 - 150','150 - 200','über 200'];
  $('legend-classes').replaceChildren(...labels.map((text,index)=>{const li=document.createElement('li'),swatch=document.createElement('span'),range=document.createElement('span');swatch.className='legend-swatch';swatch.textContent=String(index+1);swatch.style.background=report.colors[index];swatch.style.color=swatchTextColor(report.colors[index]);range.className='legend-range';range.textContent=text;li.append(swatch,range);li.setAttribute('aria-label',`Klasse ${index+1}: ${text} Prozent`);return li;}));
  document.querySelector('.legend-direction').textContent='Bis 100 %: alle gewählten Grenzwerte erfüllt';$('legend-footnote').textContent='Fehlende Werte bleiben unbekannt';
  $('scope-note').textContent='Entfernungsziele im erfassten Bestand. Keine Bewertung von Qualität, freien Plätzen oder Terminen.';
  $('model-credit').textContent='Kombinierte Entfernungsgrenzen im vereinfachten Wegenetz';
}

async function recomputeComparison(){
  if(!activeRegion||!map||!report||!comparisonMode())return;
  resetFine();coarseComparisonText='';
  compareAbort?.abort();compareAbort=new AbortController();const controller=compareAbort;
  const selection=criteria();renderComparisonLegend();
  if(!selection.length){map.clearComparison();showRegionFacilities([]);$('comparison-result').textContent='Bitte mindestens ein Angebot auswählen.';return;}
  showRegionFacilities(selection.map(row=>row.id));
  $('comparison-result').textContent='Entfernungen werden kombiniert …';
  try{
    const areaMask=district?(width,height)=>districtRasterMask(district,report.image_coordinates,width,height):undefined;
    const result=await composeHeatmap({root:regionRoot,criteria:selection,colors:report.colors,schoolAlternatives:$('school-alternatives').checked,signal:controller.signal,areaMask});
    if(controller.signal.aborted||!comparisonMode())return;
    map.showComparison(result.url,selection.map(row=>row.id));map.showSites($('show-sites').checked);
    coarseComparisonText=comparisonSummary(result,district?`${district.name} im 1-km-Raster`:'Im 1-km-Landesraster');
    $('comparison-result').textContent=coarseComparisonText;
    $('map-status').hidden=!selection.some(row=>row.id.startsWith('hospital_'));
    if(!$('map-status').hidden)$('map-status').textContent='Klinik-Fachgebiete sind in OSM stark lückenhaft. Vergleich nur innerhalb des erfassten Bestands.';
    scheduleFine();
  }catch(error){if(!controller.signal.aborted&&error.name!=='AbortError')$('comparison-result').textContent=error.message;}
}

async function inspectComparisonPoint(selectedPoint,ownRequest){
  const selection=criteria();
  if(!selection.length){$('point-title').textContent='Bitte zuerst Angebote auswählen';return;}
  try{
    const results=await Promise.all(selection.map(async row=>{const lon=Number(selectedPoint.lng??selectedPoint[0]),lat=Number(selectedPoint.lat??selectedPoint[1]);const params=new URLSearchParams({region:activeRegion,category:row.id,lon,lat});return {criterion:row,result:staticMode?await staticPoint({region:activeRegion,category:row.id,lon,lat}):await load(`/api/route?${params}`)};}));
    if(ownRequest!==requestNumber)return;
    const outcome=evaluateCell(results.map(({criterion,result})=>({id:criterion.id,limit:criterion.km*1000,metres:result.status==='ok'?result.meters:null})),$('school-alternatives').checked);
    $('point-title').textContent=!outcome.known?'Nicht vollständig berechenbar':outcome.matched?'Alle Grenzen erfüllt':'Mindestens eine Grenze überschritten';
    $('point-result').replaceChildren();
    for(const {criterion,result}of results){const p=document.createElement('p');p.textContent=`${categories[criterion.id].label}: ${result.status==='ok'?formatDistance(result.meters):'keine Berechnung'} · Grenze ${formatNumber(criterion.km)} km`;$('point-result').append(p);}
    let routeCandidates=results.filter(row=>row.result.status==='ok');
    const ratio=row=>row.result.meters/(row.criterion.km*1000);
    if($('school-alternatives').checked){const schools=routeCandidates.filter(row=>categories[row.criterion.id].parent==='schools').sort((a,b)=>ratio(a)-ratio(b));routeCandidates=routeCandidates.filter(row=>categories[row.criterion.id].parent!=='schools');if(schools[0])routeCandidates.push(schools[0]);}
    const worst=routeCandidates.sort((a,b)=>ratio(b)-ratio(a))[0];
    if(worst){if(worst.result.geometry)map.showRoute(worst.result.geometry);const p=document.createElement('p');p.className='route-meta';p.textContent=staticMode?'Vergleich auf Basis der 100-m-Rasterwerte. Keine genaue Weglinie.':`Gezeichneter Modellweg: ${categories[worst.criterion.id].label}`;$('point-result').append(p);}
  }catch(error){if(ownRequest===requestNumber)$('point-title').textContent='Punktvergleich nicht verfügbar';}
}

function resetFine(){
  clearTimeout(fineTimer);fineAbort?.abort();++fineSequence;
  if(!activeRegion||!map)return;
  map.clearFine();$('raster-credit').textContent='Raster 1 × 1 km · ';
  $('raster-credit').title='';$('atlas-subtitle').textContent='Erreichbarkeit im 1 × 1-km-Raster. Beim Hineinzoomen: 100-m-Detailausschnitt.';
  if(comparisonMode()&&coarseComparisonText)$('comparison-result').textContent=coarseComparisonText;
}

function scheduleFine({moving=false}={}){
  resetFine();
  if(moving||!activeRegion||!map)return;
  if(map.viewport().zoom<11)return;
  $('raster-credit').textContent='100-m-Detailraster wird geladen · ';
  $('atlas-subtitle').textContent='1-km-Übersicht · 100-m-Detailausschnitt wird geladen …';
  const current=fineSequence;
  fineTimer=setTimeout(()=>loadFine(current),100);
}

async function loadFine(current){
  if(current!==fineSequence||!activeRegion||!map)return;
  const view=map.viewport(),bounds=view.bounds;
  const dx=(bounds[2]-bounds[0])*.08,dy=(bounds[3]-bounds[1])*.08;
  const expanded=[bounds[0]-dx,bounds[1]-dy,bounds[2]+dx,bounds[3]+dy];
  const padded=district?intersectBounds(expanded,district.bounds):expanded;
  if(!padded){resetFine();return;}
  const selection=comparisonMode()?criteria():[{id:selected}];
  if(!selection.length){$('raster-credit').textContent='Raster 1 × 1 km · ';return;}
  const controller=new AbortController();fineAbort=controller;const currentMap=map;
  try{
    const params=new URLSearchParams({region:activeRegion,bbox:padded.map(value=>value.toFixed(5)).join(','),categories:selection.map(row=>row.id).join(','),kind:comparisonMode()?'values':'heat'});
    const result=staticMode?await staticGrid({region:activeRegion,bounds:padded,categories:selection.map(row=>row.id),kind:comparisonMode()?'values':'heat',colors:report.colors,signal:controller.signal,nativeLayers:true}):await load(`/api/grid?${params}`,controller.signal);
    if(current!==fineSequence||controller.signal.aborted||map!==currentMap)return;
    let url=result.images[selected];
    if(comparisonMode()){
      const areaMask=district?(width,height)=>districtRasterMask(district,result.coordinates,width,height):undefined;
      const combined=await composeHeatmap({criteria:selection,colors:report.colors,schoolAlternatives:$('school-alternatives').checked,signal:controller.signal,layerUrls:result.images,layerData:result.layers,areaMask});
      if(current!==fineSequence||controller.signal.aborted||map!==currentMap)return;
      url=combined.url;
      $('comparison-result').textContent=comparisonSummary(combined,district?`${district.name} im sichtbaren 100-m-Detailausschnitt`:'Im geladenen 100-m-Detailausschnitt');
    }
    map.showFine(url,result.coordinates);$('raster-credit').textContent='Detailraster 100 × 100 m · ';
    $('atlas-subtitle').textContent='Erreichbarkeit im 100 × 100-m-Detailausschnitt. Außen bleibt die 1-km-Übersicht.';
  }catch(error){if(current===fineSequence&&error.name!=='AbortError'){resetFine();$('raster-credit').title='100-m-Detailraster nicht geladen. Weiter hineinzoomen oder lokalen Server prüfen.';}}
}

async function selectRegion(code, requestedDistrict){
  const entry=code?manifest.regions.find(row=>row.id===code):{...manifest.population,name:'Deutschland',id:'DE'};
  if(!entry)return;
  clearTimeout(fineTimer);fineAbort?.abort();++fineSequence;
  facilitiesAbort?.abort();facilitySelection='';regionFacilities=[];
  districtAbort?.abort();districtRoot='';setDistrictStatus();
  $('map').dataset.markersReady='false';
  displayRoot=globalThis.DecompressionStream?entry.display??'':'';
  coarseComparisonText='';const generation=++regionGeneration;regionAbort?.abort();compareAbort?.abort();regionAbort=new AbortController();const controller=regionAbort;
  map?.destroy();map=null;report=null;places=[];regionPlaces=[];districts=[];district=undefined;point=undefined;++requestNumber;$('point-card').hidden=true;$('search').value='';$('search-results').hidden=true;
  $('district-control').hidden=true;$('district-select').length=1;
  activeRegion=code;$('region-select').value=code;updateUrl();
  $('region-detail').hidden=!code;$('country-intro').hidden=Boolean(code);document.querySelector('.map-search').hidden=!code;document.querySelector('.legend').hidden=false;document.querySelector('.map-context').hidden=false;$('map-instruction').hidden=!code;$('method-open').disabled=true;$('check-center').disabled=true;
  $('population-credit').hidden=Boolean(code);
  $('country-back').hidden=!code;$('raster-credit').hidden=false;
  document.querySelector('.toggle-row').hidden=!code;
  $('raster-credit').textContent=code?'Raster 1 × 1 km · ':'Raster 4 × 4 km · ';
  $('map-status').hidden=false;$('map-status').textContent=code?'Landesdaten werden geladen …':'Deutschlandübersicht wird geladen …';
  $('atlas-heading').textContent='Wo lebst du?';$('atlas-subtitle').textContent=code?'Erreichbarkeit im 1 × 1-km-Raster.':'Wo viele Menschen leben: Bevölkerungsdichte nach Zensus 2022.';
  document.querySelector('.topbar-center').textContent=code?'Gesundheit · Alltag · Mobilität · Freizeit':'Bevölkerung · Bundesländer';
  $('reset-view').setAttribute('aria-label',code?'Gewähltes Bundesland anzeigen':'Ganz Deutschland anzeigen');
  $('reset-view').title=code?'Gewähltes Bundesland anzeigen':'Ganz Deutschland anzeigen';
  if(!entry?.ready){$('map-status').textContent='Für dieses Bundesland werden die Detaildaten noch aufbereitet.';return;}
  regionRoot=entry.root;
  try{
    const [dataReport,facilities,placeData,districtData,display]=await Promise.all([
      load(`${regionRoot}report.json`,controller.signal),
      code&&!displayRoot?load(`${regionRoot}facilities.json`,controller.signal):[],
      displayRoot?loadPacked(`${displayRoot}places.bin`,controller.signal):code?load(`${regionRoot}places.json`,controller.signal):[],
      entry.districtIndex?load(entry.districtIndex,controller.signal):entry.districts?(displayRoot?loadPacked(`${displayRoot}districts.bin`,controller.signal):load(entry.districts,controller.signal)):null,
      displayRoot?loadPacked(`${displayRoot}base.bin`,controller.signal):null,
    ]);
    if(generation!==regionGeneration)return;
    if(!code){
      report=dataReport;renderPopulation();
      const available=manifest.regions.filter(region=>region.ready);
      if(available.length===1)$('country-scope').textContent=`Detailkarten stehen für ${available[0].name} bereit. Wähle das Land auf der Karte oder in der Liste.`;
      const created=await createMap({report,facilities:[],places:[],dataRoot:regionRoot,initialCategory:'population',signal:controller.signal,onRegion:selectRegion,availableRegions:new Set(available.map(region=>region.id)),onReady:()=>{if(generation===regionGeneration)$('map-status').hidden=true;}});
      if(generation!==regionGeneration){created.destroy();return;}map=created;$('method-open').disabled=false;return;
    }
    report=dataReport;regionFacilities=facilities;report.region_name??=entry.name;report.region_id??=entry.id;places=regionPlaces=placeData;configureCategories(report.category_specs);if(!categories[selected])selected='hospital';
    if(display){display.root=displayRoot;report.unclassified_count=display.unclassified;}
    districts=districtData?.districts??[];
    districtRoot=entry.districtIndex?.replace(/index\.json$/,'')??'';
    $('comparison-panel').hidden=!comparisonMode();$('single-options').hidden=comparisonMode();
    $('site-region-label').textContent=`in ${report.region_name}`;$('data-date').textContent=`OSM-Datenstand ${deDate(report.osm_timestamp||report.retrieved_at)}`;
    renderMethod(facilities);renderCriteria();setupSearch();renderMenu();renderPresentation();
    if(staticMode){const note=document.createElement('p');note.className='report-note';note.textContent='Öffentliche Webspace-Version: Detailraster werden als vorberechnete 100-m-Dateien geladen. Punktabfragen lesen den Rasterwert im Browser; sie liefern keine genaue Weglinie oder adressgenaue Entfernung.';$('method-content').prepend(note);}
    const created=await createMap({report,facilities,places:placeData,display,dataRoot:regionRoot,initialCategory:selected,signal:controller.signal,onPoint:inspectPoint,onRegion:code?undefined:selectRegion,onViewport:scheduleFine,onReady:()=>{if(generation===regionGeneration)$('map-status').hidden=true;}});
    if(generation!==regionGeneration){created.destroy();return;}
    map=created;
    if(!display)$('map').dataset.markersReady='true';
    if(districts.length){
      if($('district-label'))$('district-label').textContent=districtData.label??'Landkreis oder kreisfreie Stadt';
      for(const row of [...districts].sort((a,b)=>a.name.localeCompare(b.name,'de')))$('district-select').add(new Option(row.name,row.id));
      $('district-control').hidden=false;
      if(districts.some(row=>row.id===requestedDistrict))selectDistrict(requestedDistrict);
    }
    map.setOpacity(Number($('opacity').value)/100);map.setSiteOpacity(Number($('site-opacity').value)/100);map.showSites($('show-sites').checked);applyEnergy();$('check-center').disabled=!code;$('method-open').disabled=false;selectCategory(selected);
  }catch(error){if(generation===regionGeneration&&error.name!=='AbortError'){$('map-status').hidden=false;$('map-status').textContent=error.message;}}
}

for (const button of document.querySelectorAll('[data-group]')) button.addEventListener('click', () => {
  if (!report) return;
  selectCategory(groupSelections[button.dataset.group] || Object.keys(categories).find(key => categories[key].group === button.dataset.group));
});
$('category-detail').addEventListener('change', event => selectCategory(event.target.value));
$('cuisine-filter').addEventListener('change',applyCuisine);
$('region-select').addEventListener('change',event=>selectRegion(event.target.value));
$('district-select').addEventListener('change',event=>selectDistrict(event.target.value));
$('country-back').addEventListener('click',()=>selectRegion(''));
$('comparison-mode').addEventListener('change',()=>{
  fineAbort?.abort();++fineSequence;map?.clearFine();
  document.querySelector('.data-summary').hidden=comparisonMode();
  $('comparison-panel').hidden=!comparisonMode();$('single-options').hidden=comparisonMode();
  renderCuisine();
  if(comparisonMode())recomputeComparison();else{compareAbort?.abort();selectCategory(selected);document.querySelector('.legend-direction').textContent='Dunkelblau: kurze Wege · Hellgelb: weite Wege';}
  if(point)inspectPoint(point);
});
$('school-alternatives').addEventListener('change',()=>{recomputeComparison();if(point)inspectPoint(point);});
document.addEventListener('click',event=>{if(!event.target.closest('.map-search')){$('search-results').hidden=true;$('search').setAttribute('aria-expanded','false');}});
$('check-center').addEventListener('click', () => { if (map) inspectPoint(map.center()); });
$('opacity').addEventListener('input', event => { $('opacity-output').textContent = `${event.target.value} %`; map?.setOpacity(Number(event.target.value) / 100); });
$('show-sites').addEventListener('change', event => map?.showSites(event.target.checked));
try{const saved=localStorage.getItem('atlas.siteOpacity');if(saved!==null&&Number.isFinite(Number(saved)))$('site-opacity').value=String(Math.max(0,Math.min(100,Number(saved))));}catch{}
$('site-opacity-output').textContent=`${$('site-opacity').value} %`;
$('site-opacity').addEventListener('input',event=>{const value=Number(event.target.value);$('site-opacity-output').textContent=`${value} %`;map?.setSiteOpacity(value/100);try{localStorage.setItem('atlas.siteOpacity',String(value));}catch{}});
async function applyEnergy(){const current=map;if(!current)return;try{await current.setEnergy({wind:$('show-wind').checked,solar:$('show-solar').checked});}catch(error){if(map===current&&error.name!=='AbortError'){$('map-status').hidden=false;$('map-status').textContent=error.message;}}}
for(const id of ['show-wind','show-solar'])$(id).addEventListener('change',applyEnergy);
$('reset-view').addEventListener('click', () => { map?.home(); $('search').value = ''; $('search-results').hidden = true; $('search').setAttribute('aria-expanded', 'false'); });
$('point-close').addEventListener('click', () => { ++requestNumber; point = undefined; map?.clearPoint(); $('point-card').hidden = true; $('map-instruction').hidden = false; });
$('method-open').addEventListener('click', () => $('method-dialog').showModal());
$('method-close').addEventListener('click', () => $('method-dialog').close());
$('method-dialog').addEventListener('click', event => { if (event.target === $('method-dialog')) { const box = event.target.getBoundingClientRect(); if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) event.target.close(); } });

async function start() {
  try {
    const runtime=await load('runtime.json');if(!['server','static'].includes(runtime.mode))throw new Error('Unbekannte Bereitstellung.');staticMode=runtime.mode==='static';
    if(new URLSearchParams(location.search).get('umfeld')==='energie'){$('show-wind').checked=true;$('show-solar').checked=true;}
    manifest=await load('data/germany.json');
    for(const region of [...manifest.regions].sort((a,b)=>a.name.localeCompare(b.name,'de'))){const option=document.createElement('option');option.value=region.id;option.textContent=region.name;$('region-select').append(option);}
    $('region-select').disabled=false;
    const params=new URL(location.href).searchParams;
    const requested=params.get('land');
    await selectRegion(manifest.regions.some(row=>row.id===requested)?requested:'',params.get('kreis'));
  } catch (error) {
    $('map-status').textContent = `${error.message} Bitte den lokalen Server verwenden und die Seite neu laden.`;
    $('map-status').classList.add('error-note');
    console.error(error);
  }
}
start();
