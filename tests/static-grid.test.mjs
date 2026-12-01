import assert from 'node:assert/strict';
import test from 'node:test';
import {rasterPixel} from '../web/static-grid.js';
test('static point reads encoded metres and keeps unknown/outside separate',()=>{
 const layer={width:3,height:1,pixels:new Uint8ClampedArray([0,3,232,255,0,0,0,128,0,0,0,0])};
 assert.equal(rasterPixel(layer,[13,52,14,53],13.1,52.5),1000);
 assert.equal(rasterPixel(layer,[13,52,14,53],13.5,52.5),null);
 assert.equal(rasterPixel(layer,[13,52,14,53],13.9,52.5),null);
 assert.equal(rasterPixel(layer,[13,52,14,53],12,52.5),null);
});
