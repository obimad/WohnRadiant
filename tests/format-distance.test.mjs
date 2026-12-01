import assert from 'node:assert/strict';
import test from 'node:test';
import * as presentation from '../web/categories.js';

test('distance uses metres below one kilometre and German decimal kilometres above', () => {
  assert.equal(typeof presentation.formatDistance, 'function');
  assert.equal(presentation.formatDistance(420), '420 m');
  assert.equal(presentation.formatDistance(1500), '1,5 km');
  assert.equal(presentation.formatDistance(1000), '1 km');
  assert.equal(presentation.formatDistance(999.6), '1 km');
});

test('legend gives every class a number and explicit numerical bounds', () => {
  assert.equal(typeof presentation.legendBins, 'function');
  const bins = presentation.legendBins([1, 2, 4, 8, 16, 24]);
  assert.equal(bins.length, 7);
  assert.deepEqual(bins.map(bin => bin.number), [1, 2, 3, 4, 5, 6, 7]);
  assert.equal(bins[0].label, '< 1');
  assert.equal(bins[6].label, 'ab 24');
});

test('swatch numbers get contrasting black or white text', () => {
  assert.equal(typeof presentation.swatchTextColor, 'function');
  for (const color of ['#00224e', '#2a406c', '#575d6d', '#7d7c78', '#a59c74', '#d2c060', '#fee838']) {
    const text = presentation.swatchTextColor(color);
    assert.ok(text === '#000000' || text === '#ffffff');
    const rgb = color.match(/[a-f\d]{2}/gi).map(v => parseInt(v, 16) / 255);
    const light = rgb.map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
    const y = light[0] * .2126 + light[1] * .7152 + light[2] * .0722;
    assert.ok((text === '#000000' ? (y + .05) / .05 : 1.05 / (y + .05)) >= 4.5);
  }
});
