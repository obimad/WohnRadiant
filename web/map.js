import * as maplibregl from './vendor/maplibre-gl.mjs';
import {createPlaceLabels} from './places.js?v=20261201-standortpunkte';
import {joinRoads,loadPacked,roadsForView} from './display-data.js';

function emptyCollection() { return { type: 'FeatureCollection', features: [] }; }

export async function createMap({ report, facilities, places, display, onPoint, onReady,onRegion,onViewport,availableRegions,dataRoot='data/',initialCategory='hospital',signal }) {
  const categories = Object.keys(report.category_specs);
  const homeBounds=[[report.image_coordinates[0][0],report.image_coordinates[2][1]],[report.image_coordinates[2][0],report.image_coordinates[0][1]]];
  const map = new maplibregl.Map({ container: 'map', style: { version: 8, sources: {}, layers: [{ id: 'background', type: 'background', paint: { 'background-color': '#eef0f3' } }] },
    center: [10.4, 51.2], zoom: 6.6, minZoom: 3, maxZoom: 16, maxBounds: [[-15,30],[35,68]], attributionControl: false, dragRotate: false, pitchWithRotate: false });
  const container = document.getElementById('map');
  container.dataset.renderState = 'loading';
  for (const event of ['movestart', 'dataloading', 'resize', 'styledata']) map.on(event, () => { container.dataset.renderState = 'rendering'; });
  map.on('idle', () => { container.dataset.renderState = 'idle'; });
  if(onViewport){map.on('movestart',()=>onViewport({moving:true}));map.on('moveend',()=>onViewport());}
  let district;
  const fitHome=(duration=0)=>map.fitBounds(district ? [[district.bounds[0],district.bounds[1]],[district.bounds[2],district.bounds[3]]] : homeBounds,{padding:{top:onRegion?55:75,bottom:onRegion?(container.clientWidth<600?165:220):155,left:35,right:35},duration});
  const resizeObserver = new ResizeObserver(() => {map.resize();if(onRegion)fitHome();});
  resizeObserver.observe(container);
  map.on('remove', () => resizeObserver.disconnect());
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right');
  let originMarker;
  let activeCategory = initialCategory,opacity=1,siteOpacity=.6;
  let siteCategories=[initialCategory],cuisineFilter='';
  function filterSites(){if(!map.getLayer('sites'))return;map.setFilter('sites',['all',['any',...siteCategories.map(category=>['in',category,['get','categories']])],...(cuisineFilter?[['in',cuisineFilter,['get','cuisine_list']]]:[]),...(district?[['within',district.border]]:[])]);}
  let clickHandled = false;
  let globalPopup;
  let placeLabels,searchMarker,abortHandler;
  let roadsAbort,activeRoads='';
  async function updateRoads(){
    if(!display||!map.getSource('roads'))return;
    const bounds=map.getBounds();
    const keys=map.getZoom()>=10?roadsForView(display.roadTiles,[bounds.getWest(),bounds.getSouth(),bounds.getEast(),bounds.getNorth()]):[];
    const key=keys.join(',');
    if(key===activeRoads)return;
    activeRoads=key;roadsAbort?.abort();
    if(!keys.length){map.getSource('roads').setData(display.roads);return;}
    const controller=new AbortController();roadsAbort=controller;
    try{
      const tiles=await Promise.all(keys.map(id=>loadPacked(`${display.root}roads/${id}.bin`,controller.signal,'low')));
      if(!controller.signal.aborted&&!closed)map.getSource('roads').setData(joinRoads(tiles));
    }catch(error){if(!controller.signal.aborted&&!closed){activeRoads='';map.getSource('roads').setData(display.roads);}}
  }
  function siteCollection(rows){
    return {type:'FeatureCollection',features:rows.map(row=>({type:'Feature',geometry:{type:'Point',coordinates:[row.lon,row.lat]},properties:{id:row.id,name:row.name,street:row.street,city:row.city,categories:row.categories,routable:row.routable,verification_url:row.verification_url||'',cuisine:row.cuisine||'',cuisine_list:(row.cuisine||'').split(';').map(value=>value.trim()).filter(Boolean)}}))};
  }
  function overlapsSite({left,top,right,bottom}){
    if(!siteOpacity)return false;
    const layers=['sites','energy-point'].filter(id=>map.getLayer(id)&&map.getLayoutProperty(id,'visibility')!=='none');
    return layers.length>0&&map.queryRenderedFeatures([[left,top],[right,bottom]],{layers}).length>0;
  }
  const countryMarkers=[];
  let closed=false,energyPromise,energyVisible={wind:false,solar:false};
  const energyAbort=new AbortController();
  function showEnergyInfo(props,lngLat){
    const content=document.createElement('div'),type=document.createElement('strong');type.textContent=props.kind==='wind'?(props.source_type==='generator'?'Windenergieanlage':'Windpark'):'Solarpark / Solarkraftwerk';content.append(type);
    const name=document.createElement('p');name.textContent=props.name||'Ohne Namensangabe im OSM-Bestand';content.append(name);
    const link=document.createElement('a');link.textContent='OSM-Eintrag ansehen ↗';if(/^(node|way|relation)\/\d+$/.test(props.id)){link.href=`https://www.openstreetmap.org/${props.id}`;link.target='_blank';link.rel='noreferrer';content.append(link);}
    globalPopup?.remove();globalPopup=new maplibregl.Popup().setLngLat(lngLat).setDOMContent(content).addTo(map);
  }
  async function setEnergy(value){
    energyVisible=value;
    if(!value.wind&&!value.solar&&!map.getSource('energy'))return;
    if(!energyPromise)energyPromise=fetch(`${dataRoot}energy.geojson?v=${encodeURIComponent(report.energy_updated_at||report.built_at)}`,{signal:energyAbort.signal}).then(response=>{if(!response.ok)throw new Error('Energieanlagen konnten nicht geladen werden.');return response.json();}).catch(error=>{energyPromise=null;throw error;});
    const data=await energyPromise;if(closed)return;
    if(!map.getSource('energy')){
      map.addSource('energy',{type:'geojson',data});
      const color=['match',['get','kind'],'wind','#7045a1','#bf7900'];
      map.addLayer({id:'energy-fill',type:'fill',source:'energy',filter:['==',['geometry-type'],'Polygon'],paint:{'fill-color':color,'fill-opacity':.4}},'roads-casing');
      map.addLayer({id:'energy-line',type:'line',source:'energy',filter:['==',['geometry-type'],'Polygon'],paint:{'line-color':color,'line-width':['interpolate',['linear'],['zoom'],4,.5,9,1.6,12,2.5]}},'state-outline-casing');
      map.addLayer({id:'energy-point',type:'circle',source:'energy',filter:['==',['geometry-type'],'Point'],paint:{'circle-color':color,'circle-radius':['interpolate',['linear'],['zoom'],4,.8,7,1.2,9,1.8,11,2.8,13,4.5,16,5.5],'circle-opacity':siteOpacity,'circle-stroke-opacity':siteOpacity,'circle-stroke-width':['interpolate',['linear'],['zoom'],4,.4,9,.7,13,1.2,16,1.6],'circle-stroke-color':'#fff'}});
    }
    const kinds=Object.keys(energyVisible).filter(kind=>energyVisible[kind]);
    for(const layer of ['energy-fill','energy-line','energy-point']){
      const expression=['in',['get','kind'],['literal',kinds]];
      map.setFilter(layer,layer==='energy-point'?['all',['==',['geometry-type'],'Point'],expression]:['all',['==',['geometry-type'],'Polygon'],expression]);
    }
  }
  function ensureHeat(category){
    if(map.getSource(`heat-${category}`))return;
    map.addSource(`heat-${category}`,{type:'image',url:`${dataRoot}heat-${category}.png?v=${encodeURIComponent(report.presentation_updated_at||report.built_at)}`,coordinates:report.image_coordinates});
    map.addLayer({id:`heat-${category}`,type:'raster',source:`heat-${category}`,layout:{visibility:'visible'},paint:{'raster-opacity':opacity,'raster-fade-duration':0,'raster-resampling':'nearest'}},map.getLayer('water')?'water':undefined);
  }
  const loaded = new Promise((resolve, reject) => {
    abortHandler=()=>{roadsAbort?.abort();placeLabels?.destroy();for(const marker of countryMarkers)marker.remove();map.remove();reject(new DOMException('Abgebrochen','AbortError'));};
    signal?.addEventListener('abort',abortHandler,{once:true});
    let ready = false;
    map.on('error', event => { if (!ready) reject(event.error || new Error('Kartendarstellung fehlgeschlagen.')); });
    map.on('load', () => {
      try {
        map.addSource('states', { type: 'geojson', data: display?.boundaries??`${dataRoot}boundaries.geojson` });
        map.addLayer({ id: 'land', type: 'fill', source: 'states', paint: { 'fill-color': ['case', ['==', ['get', 'name'], 'Berlin'], '#f7f8fa', '#f1f5f9'] } });
        ensureHeat(activeCategory);
        map.addSource('water', { type: 'geojson', data: display?.water??`${dataRoot}water.geojson` });
        map.addLayer({ id: 'water', type: 'fill', source: 'water', paint: { 'fill-color': '#e2e8f0', 'fill-outline-color': '#64748b', 'fill-opacity': 1 } });
        map.addSource('roads', { type: 'geojson', data: display?.roads??`${dataRoot}roads.geojson` });
        map.addLayer({ id: 'roads-casing', type: 'line', source: 'roads', paint: { 'line-color': '#f9f6e9', 'line-width': ['interpolate', ['linear'], ['zoom'], 6, .7, 12, 3], 'line-opacity': .63 } });
        map.addLayer({ id: 'roads-line', type: 'line', source: 'roads', paint: { 'line-color': '#64748b', 'line-width': ['interpolate', ['linear'], ['zoom'], 6, .2, 12, 1.1], 'line-opacity': .4 } });
        map.addLayer({ id: 'state-outline-casing', type: 'line', source: 'states', paint: { 'line-color': '#ffffff', 'line-width': 3 } });
        map.addLayer({ id: 'state-outline', type: 'line', source: 'states', paint: { 'line-color': '#223047', 'line-width': 1.2, 'line-dasharray': [3, 2] } });
        map.addSource('sites', { type: 'geojson', data: siteCollection(facilities.filter(row=>row.categories.some(category=>categories.includes(category)))) });
        map.addLayer({ id: 'sites', type: 'circle', source: 'sites', filter: ['in', activeCategory, ['get', 'categories']], paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 4,.8,7,1.2,9,1.8,11,2.8,13,4.5,16,6], 'circle-color': '#ffffff', 'circle-stroke-color': '#14243d', 'circle-stroke-width': ['interpolate',['linear'],['zoom'],4,.4,9,.7,13,1.2,16,1.6], 'circle-opacity': siteOpacity,'circle-stroke-opacity':siteOpacity } });
        map.addSource('route', { type: 'geojson', data: emptyCollection() });
        map.addLayer({ id: 'route-casing', type: 'line', source: 'route', paint: { 'line-color': '#fffef5', 'line-width': 6 } });
        map.addLayer({ id: 'route-line', type: 'line', source: 'route', paint: { 'line-color': '#111827', 'line-width': 3, 'line-dasharray': [2, 1] } });
        placeLabels=createPlaceLabels(map,maplibregl,places,overlapsSite);
        if(onRegion){
          for(const region of report.regions){
            const available = !availableRegions || availableRegions.has(region.id);
            const button=document.createElement(available ? 'button' : 'span');button.className='state-map-label';button.title=region.name;
            const full=document.createElement('span');full.className='state-full';full.textContent=region.name;
            const short=document.createElement('span');short.className='state-short';short.textContent=region.id.slice(3);button.append(full,short);
            if (available) {
              button.type='button';button.setAttribute('aria-label',`${region.name} auswählen`);
              button.addEventListener('click',event=>{event.stopPropagation();onRegion(region.id);});
            }
            const offset=region.id==='DE-BE'?[0,-15]:region.id==='DE-BB'?[12,10]:[0,0];
            countryMarkers.push(new maplibregl.Marker({element:button,offset}).setLngLat(region.label).addTo(map));
          }
        }
        map.on('click', 'sites', event => {
          clickHandled = true;
          const props = event.features[0].properties;
          const content = document.createElement('div');
          const title = document.createElement('strong'); title.textContent = props.name; content.append(title);
          const address = document.createElement('p'); address.textContent = [props.street, props.city].filter(Boolean).join(', ') || 'Keine Anschrift erfasst'; content.append(address);
          if(props.cuisine){const food=document.createElement('p');food.textContent=`Erfasste Küche: ${props.cuisine}`;content.append(food);}
          const link = document.createElement('a'); link.textContent = 'Eintrag in OpenStreetMap ansehen ↗';
          if (/^(node|way|relation)\/\d+$/.test(props.id)) { link.href = `https://www.openstreetmap.org/${props.id}`; link.target = '_blank'; link.rel = 'noreferrer'; content.append(link); }
          if (props.verification_url?.startsWith('https://')) {
            const source = document.createElement('p');
            const reference = document.createElement('a');
            reference.textContent = 'Geprüfte Quelle zum Standort ↗';
            reference.href = props.verification_url;
            reference.target = '_blank';
            reference.rel = 'noreferrer';
            source.append(reference);
            content.append(source);
          }
          globalPopup?.remove(); globalPopup = new maplibregl.Popup({ closeButton: true }).setLngLat(event.lngLat).setDOMContent(content).addTo(map);
        });
        map.on('mouseenter', 'sites', () => map.getCanvas().style.cursor = 'pointer');
        map.on('mouseleave', 'sites', () => map.getCanvas().style.cursor = '');
        map.on('click', event => { if (clickHandled) { clickHandled = false; return; } if(map.getLayer('energy-fill')){const hit=map.queryRenderedFeatures(event.point,{layers:['energy-fill','energy-point']})[0];if(hit){showEnergyInfo(hit.properties,event.lngLat);return;}}if(onRegion){const feature=map.queryRenderedFeatures(event.point,{layers:['land']})[0];const id=feature?.properties.id;if(id&&(!availableRegions||availableRegions.has(id)))onRegion(id);return;}onPoint(event.lngLat); });
        fitHome();
        map.on('moveend',updateRoads);
        map.once('idle', () => { ready = true; onReady(); resolve(); });
      } catch (error) { reject(error); }
    });
  });
  await loaded;
  signal?.removeEventListener('abort',abortHandler);
  return {
    setFacilities(rows){map.getSource('sites').setData(siteCollection(rows));},
    setDistrict(value, visiblePlaces) {
      district = value;
      searchMarker?.remove();globalPopup?.remove();
      placeLabels?.destroy();placeLabels=createPlaceLabels(map,maplibregl,visiblePlaces,overlapsSite);
      if (!map.getSource('district')) {
        map.addSource('district',{type:'geojson',data:emptyCollection()});
        map.addLayer({id:'district-mask',type:'fill',source:'district',filter:['==',['get','role'],'outside'],paint:{'fill-color':'#eef0f3','fill-opacity':0.82}});
        map.addLayer({id:'district-border',type:'line',source:'district',filter:['==',['get','role'],'border'],paint:{'line-color':'#174e93','line-width':2}});
      }
      map.getSource('district').setData(district ? {type:'FeatureCollection',features:['outside','border'].map(role=>({type:'Feature',properties:{role},geometry:district[role]}))} : emptyCollection());
      filterSites();fitHome();
    },
    selectCategory(category) { activeCategory = category;siteCategories=[category];ensureHeat(category);for (const c of categories)if(map.getLayer(`heat-${c}`))map.setLayoutProperty(`heat-${c}`, 'visibility', c === category ? 'visible' : 'none');if(map.getLayer('comparison'))map.setLayoutProperty('comparison','visibility','none');filterSites();globalPopup?.remove(); },
    setCuisineFilter(value){cuisineFilter=value;filterSites();},
    setOpacity(value) {opacity=value;for (const c of [...categories,'comparison','detail-grid']){const id=['comparison','detail-grid'].includes(c)?c:`heat-${c}`;if(map.getLayer(id))map.setPaintProperty(id,'raster-opacity',value);} },
    showSites(value) { map.setLayoutProperty('sites', 'visibility', value ? 'visible' : 'none'); },
    setSiteOpacity(value){siteOpacity=value;for(const id of ['sites','energy-point'])if(map.getLayer(id)){map.setPaintProperty(id,'circle-opacity',value);map.setPaintProperty(id,'circle-stroke-opacity',value);}},
    home() { searchMarker?.remove();placeLabels?.highlight(null);map.resize();fitHome(650); },
    center() { return map.getCenter(); },
    viewport(){const bounds=map.getBounds();return {zoom:map.getZoom(),bounds:[bounds.getWest(),bounds.getSouth(),bounds.getEast(),bounds.getNorth()]};},
    showFine(url,coordinates){
      if(map.getLayer('detail-grid'))map.removeLayer('detail-grid');if(map.getSource('detail-grid'))map.removeSource('detail-grid');
      map.addSource('detail-grid',{type:'image',url,coordinates});map.addLayer({id:'detail-grid',type:'raster',source:'detail-grid',paint:{'raster-opacity':opacity,'raster-fade-duration':0,'raster-resampling':'nearest'}},'water');
      container.dataset.rasterStep='100';
    },
    clearFine(){if(map.getLayer('detail-grid'))map.removeLayer('detail-grid');if(map.getSource('detail-grid'))map.removeSource('detail-grid');container.dataset.rasterStep=onRegion?'4000':'1000';},
    flyTo(place) {
      searchMarker?.remove();placeLabels?.highlight(place);
      const button=document.createElement('button');button.type='button';button.className='search-location-marker';button.setAttribute('aria-label',`Suchort ${place.name}: Entfernung prüfen`);
      const name=document.createElement('span');name.className='search-place-name';name.textContent=place.name;
      const pin=document.createElementNS('http://www.w3.org/2000/svg','svg');pin.setAttribute('viewBox','0 0 24 32');pin.classList.add('search-place-pin');
      const path=document.createElementNS(pin.namespaceURI,'path');path.setAttribute('d','M12 31S1 18 1 12a11 11 0 1 1 22 0c0 6-11 19-11 19Z');pin.append(path);
      const circle=document.createElementNS(pin.namespaceURI,'circle');circle.setAttribute('cx','12');circle.setAttribute('cy','12');circle.setAttribute('r','4');pin.append(circle);
      button.append(name,pin);button.addEventListener('click',event=>{event.stopPropagation();onPoint({lng:place.lon,lat:place.lat});});
      searchMarker=new maplibregl.Marker({element:button,anchor:'bottom'}).setLngLat([place.lon,place.lat]).addTo(map);
      map.flyTo({ center: [place.lon, place.lat], zoom: 12, duration: 800 });
    },
    setPoint(point) { originMarker?.remove(); const el = document.createElement('div'); el.className = 'origin-pin'; originMarker = new maplibregl.Marker({ element: el }).setLngLat(point).addTo(map); },
    showRoute(geometry) { map.getSource('route').setData({ type: 'Feature', geometry, properties: {} }); },
    clearPoint() { originMarker?.remove(); map.getSource('route').setData(emptyCollection()); },
    showComparison(url,ids=[]){
      for(const c of categories)if(map.getLayer(`heat-${c}`))map.setLayoutProperty(`heat-${c}`,'visibility','none');
      if(map.getLayer('comparison'))map.removeLayer('comparison');if(map.getSource('comparison'))map.removeSource('comparison');
      map.addSource('comparison',{type:'image',url,coordinates:report.image_coordinates});map.addLayer({id:'comparison',type:'raster',source:'comparison',paint:{'raster-opacity':opacity,'raster-fade-duration':0,'raster-resampling':'nearest'}},'water');
      if(ids.length){siteCategories=ids;filterSites();}
    },
    clearComparison(){for(const c of categories)if(map.getLayer(`heat-${c}`))map.setLayoutProperty(`heat-${c}`,'visibility','none');if(map.getLayer('comparison'))map.setLayoutProperty('comparison','visibility','none');map.setLayoutProperty('sites','visibility','none');},
    setEnergy,
    destroy(){closed=true;roadsAbort?.abort();energyAbort.abort();placeLabels?.destroy();searchMarker?.remove();for(const marker of countryMarkers)marker.remove();map.remove();},
  };
}
