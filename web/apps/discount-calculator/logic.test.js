const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

test('stacked discounts are not additive: 20% then 10% = 28% off', () => {
  const r = app.apply(100, [20, 10]);
  assert.ok(Math.abs(r.final - 72) < 1e-9); assert.ok(Math.abs(r.effective - 28) < 1e-9);
});
test('defaults by hand: 5,000 less 20% less 10% = 3,600, saving 1,400', () => {
  const r = app.spec.compute({ price: '5,000', discounts: '20, 10', coupon: '', tax: '0' });
  assert.equal(r.items[0].value, '3,600.00'); assert.equal(r.items[1].value, '1,400.00'); assert.equal(r.items[2].value, '28.00%');
});
test('coupon after the percentages, then 17% tax', () => {
  const r = app.spec.compute({ price: '5000', discounts: '20%, 10', coupon: '200', tax: '17' });
  assert.equal(r.items[0].value, '3,400.00'); assert.equal(r.items[3].value, '3,978.00');
});
test('a coupon bigger than the price makes it free, not negative', () => {
  assert.equal(app.apply(100, [], 500).final, 0);
  assert.equal(app.apply(100, [100]).final, 0);
});
test('rejects discounts over 100%, empty discounts and bad price', () => {
  assert.throws(() => app.spec.compute({ price: '100', discounts: '120' }), /at most 100/);
  assert.throws(() => app.spec.compute({ price: '100', discounts: '' }), /at least one discount/);
  assert.throws(() => app.spec.compute({ price: 'abc', discounts: '10' }), /valid number/);
});
