const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { UNITS, spec } = require('./logic.js');
const get = (rows, id) => rows.find(r => r.id === id).value;
test('180 degrees is pi radians', () => { assert.ok(Math.abs(get(L.convertUnits(UNITS, 180, 'deg'), 'rad') - Math.PI) < 1e-12); });
test('negative allowed', () => { const r = spec.compute({ value: '-90', from: 'deg' }); assert.ok(r.items.length > 0); });
