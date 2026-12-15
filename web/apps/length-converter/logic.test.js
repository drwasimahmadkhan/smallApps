const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const app = require('./logic.js');
const close = (a, b) => assert.ok(Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(b)), a + ' vs ' + b);
const get = (x, f, t) => L.convertUnits(app.UNITS, x, f).find(r => r.id === t).value;
test('known values', () => { close(get(1, 'mi', 'km'), 1.609344); close(get(12, 'in', 'ft'), 1); close(get(1, 'yd', 'ft'), 3); });
test('negative rejected', () => { assert.throws(() => app.spec.compute({ value: '-1', from: 'm' }), /at least 0/); });
