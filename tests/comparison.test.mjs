import assert from 'node:assert/strict';
import test from 'node:test';
import * as comparison from '../web/comparison.js';

test('all selected distance limits must be met', () => {
  assert.equal(typeof comparison.evaluateCell, 'function');
  const result = comparison.evaluateCell([{id:'gp',metres:4000,limit:5000},{id:'primary_school',metres:2500,limit:3000}],false);
  assert.equal(result.matched,true);
  assert.ok(Math.abs(result.score - 5/6)<1e-6);
});

test('one failed limit cannot be hidden by excellent other criteria', () => {
  assert.equal(typeof comparison.evaluateCell, 'function');
  assert.equal(comparison.evaluateCell([{id:'gp',metres:6000,limit:5000},{id:'primary_school',metres:10,limit:3000}],false).matched,false);
});

test('school alternatives are OR, then combined with doctors using AND', () => {
  assert.equal(typeof comparison.evaluateCell, 'function');
  const rows=[{id:'gp',metres:4000,limit:5000},{id:'primary_school',metres:10000,limit:3000},{id:'gymnasium',metres:2000,limit:5000}];
  assert.equal(comparison.evaluateCell(rows,true).matched,true);
  assert.equal(comparison.evaluateCell(rows,false).matched,false);
});

test('missing data cannot become a zero-distance recommendation', () => {
  assert.equal(typeof comparison.evaluateCell, 'function');
  assert.equal(comparison.evaluateCell([{id:'gp',metres:null,limit:5000}],false).known,false);
});
