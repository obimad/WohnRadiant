// Ortsauswahl, Zoomstufen und kollisionsarme Beschriftung.

const zooms={city:9,town:9,village:10,suburb:10,hamlet:10.5,quarter:11,neighbourhood:12,isolated_dwelling:13,locality:14};
const ranks={city:0,town:1,village:2,suburb:3,hamlet:4,quarter:5,neighbourhood:6,isolated_dwelling:7,locality:8,address_city:9};
export const minimumZoom=kind=>zooms[kind]??Infinity;
export const normalizePlaceName=text=>text.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ß/g,'ss').toLowerCase().trim();

function editDistance(a,b){
  let row=Array.from({length:b.length+1},(_,i)=>i);
  for(let i=0;i<a.length;i++){
    const next=[i+1];
    for(let j=0;j<b.length;j++)next.push(Math.min(next[j]+1,row[j+1]+1,row[j]+Number(a[i]!==b[j])));
    row=next;
  }
  return row[b.length];
}

export function searchPlaces(rows,query,limit=7){
  const text=normalizePlaceName(query);
  if(text.length<2)return [];
  let found=rows.map(place=>{
    const name=normalizePlaceName(place.name);
    const postal=place.postcode?.split(/[;, ]/).some(code=>code.startsWith(text));
    const score=name===text?0:name.startsWith(text)?1:postal?2:name.includes(text)?3:Infinity;
    return {place,score};
  }).filter(row=>Number.isFinite(row.score));
  if(!found.length&&text.length>=4&&!/^\d+$/.test(text)){
    const maximum=text.length>=7?2:1;
    found=rows.map(place=>({place,score:editDistance(normalizePlaceName(place.name),text)})).filter(row=>row.score<=maximum);
  }
  found.sort((a,b)=>a.score-b.score||(ranks[a.place.kind]??9)-(ranks[b.place.kind]??9)||a.place.name.localeCompare(b.place.name,'de'));
  return found.slice(0,limit).map(row=>row.place);
}

function layoutLabels(rows,{zoom,width,height,project,overlapsSite,maxLabels=160}){
  const candidates=rows
    .filter(row=>zoom>=(row.seat?5:minimumZoom(row.kind)))
    .sort((a,b)=>Number(Boolean(b.seat))-Number(Boolean(a.seat))
      ||(ranks[a.kind]??9)-(ranks[b.kind]??9)
      ||(b.population||0)-(a.population||0)
      ||a.name.localeCompare(b.name,'de'));
  const selected=[],boxes=[],keys=new Set();
  for(const row of candidates){
    const key=`${row.name}|${row.lon.toFixed(4)}|${row.lat.toFixed(4)}`;
    if(keys.has(key))continue;
    const point=project(row);
    const w=Math.min(240,Math.max(28,row.name.length*8.3+12));
    const {x,y}=point;
    const below={anchor:'top',offset:[0,5],left:x-w/2,top:y+5};
    const positions=overlapsSite?[below,
      {anchor:'bottom',offset:[0,-5],left:x-w/2,top:y-25},
      {anchor:'left',offset:[8,0],left:x+8,top:y-10},
      {anchor:'right',offset:[-8,0],left:x-w-8,top:y-10},
    ]:[below];
    const available=positions.map(position=>({...position,right:position.left+w,bottom:position.top+20})).filter(candidate=>
      candidate.left>=5&&candidate.right<=width-5&&candidate.top>=5&&candidate.bottom<=height-5
      &&!boxes.some(other=>candidate.left<other.right+5&&candidate.right>other.left-5&&candidate.top<other.bottom+4&&candidate.bottom>other.top-4));
    const unobstructed=available.find(candidate=>!overlapsSite?.(candidate));
    const box=unobstructed??(row.seat?available[0]:undefined);
    if(!box)continue;
    keys.add(key);boxes.push(box);selected.push({row,anchor:box.anchor,offset:box.offset,overSites:!unobstructed});
    if(selected.length>=maxLabels)break;
  }
  return selected;
}

export function selectLabels(rows,options){
  return layoutLabels(rows,options).map(({row})=>row);
}

export function createPlaceLabels(map,maplibregl,places,overlapsSite){
  const markers=new Map();
  let frame=0,highlighted=null,closed=false;
  function update(){
    frame=0;if(closed)return;
    const bounds=map.getBounds(),west=bounds.getWest(),east=bounds.getEast(),south=bounds.getSouth(),north=bounds.getNorth();
    const box=map.getContainer().getBoundingClientRect();
    const local=places.filter(row=>row.lon>=west&&row.lon<=east&&row.lat>=south&&row.lat<=north&&!(highlighted&&row.name===highlighted.name&&Math.abs(row.lon-highlighted.lon)<.001&&Math.abs(row.lat-highlighted.lat)<.001));
    const selected=layoutLabels(local,{zoom:map.getZoom(),width:box.width,height:box.height,project:row=>map.project([row.lon,row.lat]),overlapsSite,maxLabels:box.width<600?70:160});
    const keep=new Set(selected.map(({row})=>row.id||`${row.name}|${row.lon}|${row.lat}`));
    for(const [key,value]of markers)if(!keep.has(key)){value.remove();markers.delete(key);}
    for(const {row,anchor,offset,overSites} of selected){
      const key=row.id||`${row.name}|${row.lon}|${row.lat}`;
      const current=markers.get(key);
      if(current?.getElement().dataset.anchor===anchor){current.getElement().dataset.overSites=String(overSites);continue;}
      current?.remove();
      const node=document.createElement('div');node.className=`place-label place-label--${row.kind}`;node.dataset.kind=row.kind;node.dataset.seat=String(Boolean(row.seat));node.textContent=row.name;node.setAttribute('aria-hidden','true');
      node.dataset.anchor=anchor;node.dataset.overSites=String(overSites);
      markers.set(key,new maplibregl.Marker({element:node,anchor,offset}).setLngLat([row.lon,row.lat]).addTo(map));
    }
  }
  function schedule(){if(!frame&&!closed)frame=requestAnimationFrame(update);}
  const events=['moveend','resize','idle'];
  for(const event of events)map.on(event,schedule);
  schedule();
  return {highlight(place){highlighted=place;schedule();},update:schedule,destroy(){closed=true;cancelAnimationFrame(frame);for(const event of events)map.off(event,schedule);for(const marker of markers.values())marker.remove();markers.clear();}};
}
