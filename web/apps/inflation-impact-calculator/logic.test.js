const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
test('10% for 1 year', () => {
  const r = app.impact(100, 10, 1);
  assert.ok(Math.abs(r.futureCost - 110) < 1e-9); assert.ok(Math.abs(r.buyingPower - 100 / 1.1) < 1e-9);
});
test('doubling at ~7.2% over 10 years', () => { assert.ok(Math.abs(app.impact(1, 7.177, 10).futureCost - 2) < 0.01); });
test('rejects zero amount', () => { assert.throws(() => app.spec.compute({ amount: '0', rate: '5', years: '1' }), /Amount/); });
