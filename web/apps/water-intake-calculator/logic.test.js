const test = require('node:test');
const assert = require('node:assert/strict');
const { target, spec } = require('./logic.js');
test('target', () => { assert.ok(Math.abs(target(70, 30, false) - 2.66) < 1e-9); assert.ok(Math.abs(target(70, 0, true) - 2.81) < 1e-9); });
test('glasses', () => { const r = spec.compute({ kg: '70', ex: '30', hot: false, glass: '250', hours: '16' }); assert.equal(r.items[1].value, '11 × 250 ml'); });
