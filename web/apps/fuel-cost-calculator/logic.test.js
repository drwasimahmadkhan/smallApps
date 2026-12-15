const test = require('node:test');
const assert = require('node:assert/strict');
const { cost } = require('./logic.js');
test('km per litre round trip', () => { const r = cost(100, 10, 'kml', 250, true, 2); assert.equal(r.litres, 20); assert.equal(r.total, 5000); assert.equal(r.each, 2500); });
test('litres per 100 km', () => { const r = cost(200, 8, 'l100', 100, false, 1); assert.equal(r.litres, 16); assert.equal(r.perKm, 8); });
