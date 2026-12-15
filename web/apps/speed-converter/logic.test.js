const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const app = require('./logic.js');
const close = (a, b) => assert.ok(Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(b)), a + ' vs ' + b);
const get = (x, f, t) => L.convertUnits(app.UNITS, x, f).find(r => r.id === t).value;
test('speeds', () => { close(get(36, 'kmh', 'ms'), 10); close(get(1, 'mph', 'kmh'), 1.609344); close(get(1, 'kn', 'kmh'), 1.852); });
