const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
test('stacked discounts are not additive', () => {
  const r = app.apply(100, [20, 10]);
  assert.ok(Math.abs(r.final - 72) < 1e-9); assert.ok(Math.abs(r.effective - 28) < 1e-9);
});
test('rejects discounts over 100%', () => { assert.throws(() => app.spec.compute({ price: '100', discounts: '120' }), /at most 100/); });
