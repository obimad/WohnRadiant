// Precomputed model values: ordinary webspace needs no calculation API.
import {decodedLayer} from './comparison.js?v=20261201-schnelle-karte';
const indexes=new Map();
const mercY=lat=>Math.log(Math.tan(Math.PI/4+lat*Math.PI/360));
async function indexFor(region,signal){
  if(indexes.has(region))return indexes.get(region);
  const response=await fetch(`data/detail-100m/${region}/index.json`,{signal});
  if(!response.ok)throw new Error('Das 100-m-Datenpaket fehlt.');
  const value=await response.json();indexes.set(region,value);return value;
}
const extent=tile=>[tile.coordinates[0][0],tile.coordinates[2][1],tile.coordinates[1][0],tile.coordinates[0][1]];
const tileUrl=(region,tile,category)=>`data/detail-100m/${region}/${tile.id}/${category}.png`;
const abort=signal=>{if(signal?.aborted)throw new DOMException('Abgebrochen','AbortError');};
export function rasterPixel(layer,bounds,lon,lat){
  const [west,south,east,north]=bounds;
  if(lon<west||lon>east||lat<south||lat>north)return null;
  const x=Math.min(layer.width-1,Math.floor((lon-west)/(east-west)*layer.width));
  const y=Math.min(layer.height-1,Math.floor((mercY(north)-mercY(lat))/(mercY(north)-mercY(south))*layer.height));
  const offset=(y*layer.width+x)*4,p=layer.pixels;
  return p[offset+3]===255?p[offset]*65536+p[offset+1]*256+p[offset+2]:null;
}
export async function staticPoint({region,category,lon,lat,signal}){
  const index=await indexFor(region,signal);
  if(!index.categories.includes(category))throw new Error('Unbekannte Kategorie.');
  const tile=index.tiles.find(tile=>{const [w,s,e,n]=extent(tile);return lon>=w&&lon<=e&&lat>=s&&lat<=n;});
  if(!tile)return {status:'unavailable',message:'Für diesen Punkt ist kein Rasterwert vorhanden.'};
  const layer=await decodedLayer(tileUrl(region,tile,category),signal);abort(signal);
  const meters=rasterPixel(layer,extent(tile),lon,lat);
  return meters===null?{status:'unavailable',message:'Keine Modellverbindung im 100-m-Raster. Das belegt kein Fehlen des Angebots.'}:{status:'ok',raster:true,step_m:100,meters,km:meters/1000};
}
export async function staticGrid({region,bounds,categories,kind,colors,signal,nativeLayers=false}){
  const index=await indexFor(region,signal);
  if(categories.some(id=>!index.categories.includes(id)))throw new Error('Unbekannte Kategorie.');
  const [rw,rs,re,rn]=index.bounds;
  const [west,south,east,north]=[Math.max(bounds[0],rw),Math.max(bounds[1],rs),Math.min(bounds[2],re),Math.min(bounds[3],rn)];
  if(west>=east||south>=north)throw new Error('Ausschnitt außerhalb des Bundeslands.');
  const width=Math.max(2,Math.ceil((east-west)*111320*Math.cos((north+south)*Math.PI/360)/100));
  const height=Math.max(2,Math.ceil(width*(mercY(north)-mercY(south))/((east-west)*Math.PI/180)));
  if(width*height>200000)throw new Error('Für das Detailraster weiter hineinzoomen.');
  const tiles=index.tiles.filter(tile=>{const [w,s,e,n]=extent(tile);return w<east&&e>west&&s<north&&n>south;});
  const canvas=document.createElement('canvas');canvas.width=width;canvas.height=height;
  const ctx=canvas.getContext('2d',{willReadFrequently:true});ctx.imageSmoothingEnabled=false;
  const source=document.createElement('canvas'),sourceCtx=source.getContext('2d');
  const images={},numericLayers={};const rgb=colors.map(color=>[1,3,5].map(i=>parseInt(color.slice(i,i+2),16)));
  for(let offset=0;offset<categories.length;offset+=3){
    const batch=categories.slice(offset,offset+3);
    const loaded=await Promise.all(batch.map(category=>Promise.all(tiles.map(tile=>decodedLayer(tileUrl(region,tile,category),signal)))));
    for(let n=0;n<batch.length;n++){
    const category=batch[n],layers=loaded[n];
    abort(signal);ctx.clearRect(0,0,width,height);
    for(let i=0;i<tiles.length;i++){
      abort(signal);const tile=tiles[i],layer=layers[i],[w,s,e,n]=extent(tile);
      source.width=layer.width;source.height=layer.height;sourceCtx.putImageData(new ImageData(layer.pixels,layer.width,layer.height),0,0);
      const left=Math.round((w-west)/(east-west)*width),right=Math.round((e-west)/(east-west)*width);
      const top=Math.round((mercY(north)-mercY(n))/(mercY(north)-mercY(south))*height),bottom=Math.round((mercY(north)-mercY(s))/(mercY(north)-mercY(south))*height);
      ctx.drawImage(source,left,top,right-left,bottom-top);
    }
    if(kind==='heat'){
      const data=ctx.getImageData(0,0,width,height),p=data.data,breaks=[1000,2000,4000,8000,16000,24000];
      for(let offset=0;offset<p.length;offset+=4){
        if(!p[offset+3])continue;
        const metres=p[offset]*65536+p[offset+1]*256+p[offset+2],pixel=offset/4;
        let color;if(p[offset+3]!==255)color=((Math.floor(pixel/width)+pixel%width)%8<2)?[199,209,221]:[248,250,252];
        else{let bin=breaks.findIndex(limit=>metres<limit);if(bin<0)bin=6;color=rgb[bin];}
        p.set([...color,255],offset);
      }
      ctx.putImageData(data,0,0);
    }
    if(kind==='values'&&nativeLayers)numericLayers[category]={width,height,pixels:ctx.getImageData(0,0,width,height).data};
    else images[category]=canvas.toDataURL('image/png');
    await new Promise(resolve=>requestAnimationFrame(resolve));
    }
  }
  abort(signal);return {status:'ok',step_m:100,width,height,coordinates:[[west,north],[east,north],[east,south],[west,south]],images,layers:numericLayers};
}
