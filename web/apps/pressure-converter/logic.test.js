const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { UNITS, spec } = require('./logic.js');
const get = (rows, id) => rows.find(r => r.id === id).value;
test('32 psi is about 2.206 bar', () => { assert.ok(Math.abs(get(L.convertUnits(UNITS, 32, 'psi'), 'bar') - 2.2063) < 1e-4); });
test('1 atm is 760 mmHg', () => { assert.ok(Math.abs(get(L.convertUnits(UNITS, 1, 'atm'), 'mmhg') - 760) < 1e-3); });
