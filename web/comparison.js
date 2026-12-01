// Kombination expliziter Erreichbarkeitsgrenzen, ohne Qualitätsurteil.

const schoolIds=new Set(['school','primary_school','main_school','gymnasium']);
export function evaluateCell(criteria,schoolAlternatives=true){
  if(!criteria.length||criteria.some(row=>row.metres===null||!Number.isFinite(row.metres)))return {known:false,matched:false,score:null};
  if(criteria.some(row=>!Number.isFinite(row.limit)||row.limit<=0))throw new RangeError('Entfernungsgrenzen müssen größer als null sein.');
  const ratios=[],schools=[];
  for(const row of criteria){const ratio=row.metres/row.limit;if(schoolAlternatives&&schoolIds.has(row.id))schools.push(ratio);else ratios.push(ratio);}
  if(schools.length)ratios.push(Math.min(...schools));
  const score=Math.max(...ratios);
  return {known:true,matched:score<=1,score};
}

const cache=new Map();
const cacheLimit=96*1024*1024;
let cacheBytes=0;
export async function decodedLayer(url,signal){
  const reusable=!url.startsWith('data:');
  if(reusable&&cache.has(url)){const value=cache.get(url);cache.delete(url);cache.set(url,value);return value;}
  const response=await fetch(url,{signal});if(!response.ok)throw new Error('Numerische Entfernungsdaten fehlen.');
  const bitmap=await createImageBitmap(await response.blob());
  const canvas=document.createElement('canvas');canvas.width=bitmap.width;canvas.height=bitmap.height;
  const context=canvas.getContext('2d',{willReadFrequently:true});context.drawImage(bitmap,0,0);bitmap.close();
  const value={width:canvas.width,height:canvas.height,pixels:context.getImageData(0,0,canvas.width,canvas.height).data};
  if(reusable){if(cache.has(url))cacheBytes-=cache.get(url).pixels.byteLength;cache.set(url,value);cacheBytes+=value.pixels.byteLength;}
  while(cacheBytes>cacheLimit&&cache.size>1){const oldest=cache.keys().next().value;cacheBytes-=cache.get(oldest).pixels.byteLength;cache.delete(oldest);}
  return value;
}

export async function composeHeatmap({root,criteria,colors,schoolAlternatives,signal,layerUrls,layerData,areaMask}){
  const layers=await Promise.all(criteria.map(row=>layerData?.[row.id]??decodedLayer(layerUrls?.[row.id]??`${root}values-${row.id}.png`,signal)));
  if(!layers.length)throw new Error('Bitte mindestens ein Angebot auswählen.');
  const {width,height}=layers[0];
  if(layers.some(layer=>layer.width!==width||layer.height!==height))throw new Error('Entfernungsraster passen nicht zusammen.');
  const mask = areaMask?.(width, height);
  const rgba=new Uint8ClampedArray(width*height*4),breaks=[.25,.5,.75,1,1.5,2];
  const rgb=colors.map(color=>[1,3,5].map(i=>parseInt(color.slice(i,i+2),16)));
  const rows=criteria.map(row=>({id:row.id,limit:row.km*1000,metres:0}));
  let inside=0,known=0,matched=0;
  for(let index=0;index<width*height;index++){
    if(index%50000===0){if(signal?.aborted)throw new DOMException('Abgebrochen','AbortError');await new Promise(resolve=>requestAnimationFrame(resolve));}
    const offset=index*4;
    if(mask&&!mask[index])continue;
    if(!layers.some(layer=>layer.pixels[offset+3]>0))continue;
    inside++;
    for(let n=0;n<layers.length;n++){const p=layers[n].pixels;rows[n].metres=p[offset+3]===255?(p[offset]*65536+p[offset+1]*256+p[offset+2]):null;}
    const result=evaluateCell(rows,schoolAlternatives);
    let color;
    if(!result.known)color=((Math.floor(index/width)+index%width)%8<2)?[199,209,221]:[248,250,252];
    else{known++;if(result.matched)matched++;let bin=breaks.findIndex(limit=>result.score<=limit);if(bin<0)bin=6;color=rgb[bin];}
    rgba.set([...color,255],offset);
  }
  const canvas=document.createElement('canvas');canvas.width=width;canvas.height=height;canvas.getContext('2d').putImageData(new ImageData(rgba,width,height),0,0);
  return {url:canvas.toDataURL('image/png'),matchedPercent:known?matched/known*100:0,unknownPercent:inside?(inside-known)/inside*100:0,cellCount:inside};
}
