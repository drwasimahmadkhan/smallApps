const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const app = require('./logic.js');
const close = (a, b) => assert.ok(Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(b)), a + ' vs ' + b);
const get = (x, f, t) => L.convertUnits(app.UNITS, x, f).find(r => r.id === t).value;
test('known values', () => { close(get(1, 'kg', 'lb'), 2.2046226218); close(get(1, 'tola', 'g'), 11.6638038); close(get(1, 'maund', 'seer'), 40); close(get(1, 'tola', 'ratti'), 96); });
