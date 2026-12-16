const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { UNITS, spec } = require('./logic.js');
const get = (rows, id) => rows.find(r => r.id === id).value;
test('hours to minutes and days', () => { const r = L.convertUnits(UNITS, 36, 'h'); assert.equal(get(r, 'min'), 2160); assert.equal(get(r, 'd'), 1.5); });
test('year is 365.2425 days', () => { assert.ok(Math.abs(get(L.convertUnits(UNITS, 1, 'yr'), 'd') - 365.2425) < 1e-9); });
test('negative rejected', () => assert.throws(() => spec.compute({ value: '-1', from: 'h' })));
