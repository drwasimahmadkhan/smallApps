const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
test('zero interest', () => { const r = app.payoff(1000, 0, 300); assert.equal(r.months, 4); assert.equal(r.interest, 0); });
test('payment equal to pmt clears in n months', () => {
  const p = app.paymentFor(10000, 24, 12);
  const r = app.payoff(10000, 24, p + 1e-9);
  assert.equal(r.months, 12); assert.ok(r.rows[11].balance < 1e-6);
});
test('payment below interest never clears', () => { assert.equal(app.payoff(10000, 36, 300), null); });
test('compute reports never', () => {
  const r = app.spec.compute({ balance: '10000', apr: '36', payment: '100', target: '12' });
  assert.equal(r.items[0].value, 'Never at this payment');
});
