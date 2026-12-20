const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const form = { balance: '150,000', apr: '36', payment: '10,000', target: '12' };

test('zero interest: 1,000 at 300/month takes 4 months', () => { const r = app.payoff(1000, 0, 300); assert.equal(r.months, 4); assert.equal(r.interest, 0); });
test('payment equal to the annuity payment clears in exactly n months', () => {
  const p = app.paymentFor(10000, 24, 12);
  assert.ok(Math.abs(p - 945.60) < 0.005); // 10,000 at 2%/month for 12 months, by the annuity formula
  const r = app.payoff(10000, 24, p + 1e-9);
  assert.equal(r.months, 12); assert.ok(r.rows[11].balance < 1e-6);
});
test('defaults by hand: 150,000 at 3%/month paying 10,000 takes 21 months, last payment 2,279.33', () => {
  const r = app.spec.compute(form);
  assert.equal(r.items[0].value, '21 (1y 9m)');
  assert.equal(r.items[1].value, '52,279.33');
  assert.equal(r.items[2].value, '202,279.33');
  assert.equal(r.items[3].value, '15,069.31');
  assert.equal(r.table.rows[20][1], '2,279.33');
});
test('payment at or below the interest never clears', () => {
  assert.equal(app.payoff(10000, 36, 300), null);
  const r = app.spec.compute({ balance: '10000', apr: '36', payment: '100', target: '12' });
  assert.equal(r.items[0].value, 'Never at this payment');
});
test('payment barely above interest is flagged instead of a fake month count', () => {
  const r = app.spec.compute({ balance: '10000', apr: '1', payment: '10', target: '12' });
  assert.equal(r.items[0].value, 'More than 100 years at this payment');
});
test('rejects bad input', () => {
  assert.throws(() => app.spec.compute({ ...form, balance: '0' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...form, payment: 'abc' }), /valid number/);
  assert.throws(() => app.spec.compute({ ...form, target: '1.5' }), /whole number/);
  assert.throws(() => app.spec.compute({ ...form, apr: '-1' }), /at least 0/);
  assert.throws(() => app.spec.compute({ ...form, payment: '1e300' }), /at most/);
});
test('a blank target leaves out the set-time payment; 1 month means paying the balance plus one month of interest', () => {
  const r = app.spec.compute({ ...form, target: '' });
  assert.equal(r.items.length, 3);
  assert.equal(r.items[0].value, '21 (1y 9m)');
  const one = app.spec.compute({ ...form, target: '1' });
  assert.equal(one.items[3].label, 'Payment to clear in 1 month');
  assert.equal(one.items[3].value, '154,500.00'); // 150,000 x 1.03
});
