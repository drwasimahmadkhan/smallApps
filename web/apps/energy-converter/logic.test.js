const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { UNITS, spec } = require('./logic.js');
const get = (rows, id) => rows.find(r => r.id === id).value;
test('1 kWh = 3412 BTU and 860 kcal', () => { const r = L.convertUnits(UNITS, 1, 'kwh'); assert.ok(Math.abs(get(r, 'btu') - 3412.14) < 0.01); assert.ok(Math.abs(get(r, 'kcal') - 860.42) < 0.01); });
