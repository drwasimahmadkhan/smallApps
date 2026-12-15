const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { UNITS, spec } = require('./logic.js');
const get = (rows, id) => rows.find(r => r.id === id).value;
test('1 AC ton = 12000 BTU/h', () => { assert.ok(Math.abs(get(L.convertUnits(UNITS, 1, 'ton'), 'btuh') - 12000) < 0.01); });
test('1 hp is about 746 W', () => { assert.ok(Math.abs(get(L.convertUnits(UNITS, 1, 'hp'), 'w') - 745.7) < 0.01); });
