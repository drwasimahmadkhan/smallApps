const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const app = require('./logic.js');
const close = (a, b) => assert.ok(Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(b)), a + ' vs ' + b);
const get = (x, f, t, m) => L.convertUnits(app.units(m), x, f).find(r => r.id === t).value;
test('kanal and marla', () => { close(get(1, 'kanal', 'marla', 225), 20); close(get(1, 'marla', 'sqft', 225), 225); close(get(1, 'marla', 'sqft', 272.25), 272.25); close(get(1, 'acre', 'sqft', 225), 43560); });
test('compute uses selected marla size', () => { assert.equal(app.spec.compute({ value: '1', from: 'marla', marla: '272.25' }).table.rows[0][1], '272.25'); });
