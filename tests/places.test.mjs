import assert from 'node:assert/strict';
import test from 'node:test';
import * as places from '../web/places.js';

test('villages and smaller settlements appear only when zoomed in', () => {
  assert.equal(typeof places.minimumZoom, 'function');
  assert.ok(places.minimumZoom('city') < places.minimumZoom('village'));
  assert.ok(places.minimumZoom('village') <= places.minimumZoom('hamlet'));
});

test('search suggests the real place for a small spelling difference', () => {
  assert.equal(typeof places.searchPlaces, 'function');
  const rows = [{name:'Niedergörsdorf',kind:'village',lon:13.0,lat:51.98},{name:'Berlin',kind:'city',lon:13.4,lat:52.5}];
  const result = places.searchPlaces(rows, 'Niederörsdorf');
  assert.equal(result[0].name, 'Niedergörsdorf');
});

test('screen-space selection avoids overlapping place labels', () => {
  assert.equal(typeof places.selectLabels, 'function');
  const rows = [{name:'A',kind:'city',seat:true,lon:1,lat:1},{name:'B',kind:'town',seat:true,lon:1,lat:1}];
  const labels = places.selectLabels(rows, {zoom:12,width:600,height:400,project:() => ({x:200,y:150})});
  assert.equal(labels.length,1);
  assert.equal(labels[0].name,'A');
});

test('place labels can move aside when their preferred position would cover a site', () => {
  const rows=[{name:'Dorf',kind:'village',lon:1,lat:1}];
  const options={zoom:12,width:600,height:400,project:()=>({x:200,y:150})};
  const site={x:200,y:162};
  const overlapsSite=box=>site.x>=box.left&&site.x<=box.right&&site.y>=box.top&&site.y<=box.bottom;
  assert.deepEqual(places.selectLabels(rows,{...options,overlapsSite}),rows);
  assert.deepEqual(places.selectLabels(rows,{...options,overlapsSite:()=>true}),[]);
  const seat={...rows[0],seat:true};
  assert.deepEqual(places.selectLabels([seat],{...options,overlapsSite:()=>true}),[seat]);
});

test('overview keeps administrative seats and zooming in adds finer settlement names', () => {
  const rows = [
    {name:'Kreisstadt',kind:'town',seat:true,lon:1,lat:1},
    {name:'Weitere Stadt',kind:'city',lon:2,lat:2},
    {name:'Dorf',kind:'village',lon:3,lat:3},
    {name:'Ortsteil',kind:'quarter',lon:4,lat:4},
    {name:'Suchort',kind:'address_city',lon:5,lat:5},
  ];
  const options = {width:900,height:600,project:row=>({x:row.lon*140,y:200})};
  const namesAt = zoom => places.selectLabels(rows,{...options,zoom}).map(row=>row.name);
  assert.deepEqual(namesAt(7),['Kreisstadt']);
  assert.deepEqual(namesAt(9),['Kreisstadt','Weitere Stadt']);
  assert.deepEqual(namesAt(10),['Kreisstadt','Weitere Stadt','Dorf']);
  assert.deepEqual(namesAt(11),['Kreisstadt','Weitere Stadt','Dorf','Ortsteil']);
  assert.deepEqual(namesAt(15),namesAt(11));
  assert.equal(places.searchPlaces(rows,'Suchort')[0].name,'Suchort');
});
