const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const app = require('./logic.js');
const close = (a, b) => assert.ok(Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(b)), a + ' vs ' + b);
const get = (x, f, t) => L.convertUnits(app.UNITS, x, f).find(r => r.id === t).value;
test('decimal vs binary', () => { close(get(1, 'TB', 'GiB'), 1e12 / Math.pow(1024, 3)); close(get(1, 'KiB', 'B'), 1024); close(get(8, 'b', 'B'), 1); close(get(1, 'Gb', 'MB'), 125); });
test('labels', () => { assert.ok(app.UNITS.find(u => u.id === 'GB').label.includes('decimal')); assert.equal(new Set(app.UNITS.map(u => u.id)).size, app.UNITS.length); });
