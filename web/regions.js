import * as maplibregl from './vendor/maplibre-gl.mjs';

export async function createCountryMap(onSelect,signal){
  const map=new maplibregl.Map({container:'map',style:{version:8,sources:{},layers:[{id:'background',type:'background',paint:{'background-color':'#eef0f3'}}]},center:[10.4,51.2],zoom:5,minZoom:3,maxZoom:10,maxBounds:[[-15,30],[35,68]],attributionControl:false,dragRotate:false});
  const container=document.getElementById('map');container.dataset.renderState='loading';
  map.on('idle',()=>container.dataset.renderState='idle');
  for(const event of ['movestart','resize','dataloading'])map.on(event,()=>container.dataset.renderState='rendering');
  const bounds=[[5.7,47.2],[15.3,55.1]];
  const fit=()=>map.fitBounds(bounds,{padding:{top:55,bottom:45,left:30,right:30},duration:0});
  const observer=new ResizeObserver(()=>{map.resize();fit();});observer.observe(container);map.on('remove',()=>observer.disconnect());
  let abortHandler;
  const ready=new Promise((resolve,reject)=>{
    abortHandler=()=>{map.remove();reject(new DOMException('Abgebrochen','AbortError'));};
    signal?.addEventListener('abort',abortHandler,{once:true});
    map.on('error',event=>reject(event.error));
    map.on('load',()=>{
      map.addSource('states',{type:'geojson',data:'data/germany.geojson'});
      map.addLayer({id:'states-fill',type:'fill',source:'states',paint:{'fill-color':'#dae4f1','fill-outline-color':'#364c6a'}});
      map.addLayer({id:'states-line',type:'line',source:'states',paint:{'line-color':'#364c6a','line-width':1.3}});
      map.on('click','states-fill',event=>onSelect(event.features[0].properties.id));
      map.on('mouseenter','states-fill',()=>map.getCanvas().style.cursor='pointer');map.on('mouseleave','states-fill',()=>map.getCanvas().style.cursor='');
      fit();
      map.once('idle',resolve);
    });
  });
  await ready;
  const response=await fetch('data/germany.json',{signal});const manifest=await response.json();
  if(signal?.aborted)throw new DOMException('Abgebrochen','AbortError');
  for(const region of manifest.regions){
    const label=document.createElement('button');label.className='state-map-label';label.title=region.name;label.setAttribute('aria-label',`${region.name} auswählen`);label.addEventListener('click',event=>{event.stopPropagation();onSelect(region.id);});
    const full=document.createElement('span');full.className='state-full';full.textContent=region.name;
    const short=document.createElement('span');short.className='state-short';short.textContent=region.id.slice(3);label.append(full,short);
    const offset=region.id==='DE-BE'?[0,-15]:region.id==='DE-BB'?[12,10]:[0,0];
    new maplibregl.Marker({element:label,offset}).setLngLat(region.label).addTo(map);
  }
  signal?.removeEventListener('abort',abortHandler);
  return {destroy(){map.remove();},home(){map.resize();map.fitBounds(bounds,{padding:{top:70,bottom:55,left:30,right:30}});},center(){return map.getCenter();}};
}
