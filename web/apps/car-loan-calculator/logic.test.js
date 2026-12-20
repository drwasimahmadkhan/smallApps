const test = require('node:test');
const assert = require('node:assert/strict');
const { loan, spec } = require('./logic.js');
const form = { price: '6,500,000', down: '30', downType: 'pct', trade: '0', rate: '16', years: '5', yearly: '', fee: '' };

test('EMI by the annuity formula: 1,000,000 at 12% for 12 months = 88,848.79', () => {
  const r = loan(1200000, 200000, 0, 12, 12);
  assert.ok(Math.abs(r.emi - 88848.79) < 0.01);
  assert.equal(r.principal, 1000000);
});
test('zero rate splits evenly', () => { assert.equal(loan(1200, 0, 0, 0, 12).emi, 100); });
test('defaults by hand: 30% down leaves 4,550,000; 16% for 60 months = 110,647.16', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '110,647.16');
  assert.equal(r.items[1].value, '4,550,000.00');
  assert.equal(r.items[2].value, '1,950,000.00');
  assert.equal(r.items[3].value, '2,088,829.59');
  assert.equal(r.items[4].value, '8,588,829.59');
});
test('insurance and fee are added to the monthly figure and total cost', () => {
  const r = spec.compute({ ...form, yearly: '120,000', fee: '50,000' });
  assert.equal(r.items[1].value, '120,647.16');
  assert.equal(r.items[5].value, '9,238,829.59');
});
test('down payment as an amount and trade-in reduce the loan', () => {
  const r = spec.compute({ ...form, down: '1,000,000', downType: 'amt', trade: '500,000' });
  assert.equal(r.items[1].value, '5,000,000.00');
  // 1,200,000 left at 0% for 1 year is simply 100,000 a month with no interest
  const z = spec.compute({ ...form, price: '1,500,000', down: '20', rate: '0', years: '1' });
  assert.equal(z.items[0].value, '100,000.00');
  assert.equal(z.items[3].value, '0.00');
});
test('rejects covered price, bad percent, negative trade-in and bad length', () => {
  assert.throws(() => loan(100, 60, 40, 10, 12), /cover/);
  assert.throws(() => spec.compute({ ...form, down: '120' }), /100 or less/);
  assert.throws(() => spec.compute({ ...form, trade: '-500' }), /at least 0/);
  assert.throws(() => spec.compute({ ...form, years: '9' }), /1 to 7 years/);
  assert.throws(() => spec.compute({ ...form, price: 'abc' }), /valid number/);
  assert.throws(() => spec.compute({ ...form, downType: 'lakh' }), /percent or amount/);
  assert.throws(() => spec.compute({ ...form, years: '2.5' }), /1 to 7 years/);
  assert.throws(() => spec.compute({ ...form, down: '7,000,000', downType: 'amt' }), /cover the price/);
});
