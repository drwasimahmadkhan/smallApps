const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, afford, loanFor } = require('./logic.js');

const base = { income: '100,000', debts: '0', down: '0', rate: '0', years: '10', costs: '0', frontPct: '28', backPct: '36', ltv: '100' };

test('28% of 100,000 = 28,000 a month; at 0% for 120 months that is a 3,360,000 loan', () => {
  const r = spec.compute(base);
  assert.equal(r.items[0].value, 'Rs 3,360,000');
  assert.equal(r.items[2].value, 'Rs 28,000');
  assert.match(r.items[7].value, /housing payment limit/);
});

test('12% for 20 years: annuity factor a(240, 1%) = 90.8194, so 28,000 buys a 2,542,943 loan', () => {
  assert.ok(Math.abs(loanFor(28000, 12, 240) - 2542943.65) < 0.5);
  const r = afford({ income: 100000, debts: 0, down: 500000, rate: 12, years: 20, costs: 0, frontPct: 28, backPct: 36, ltv: 100 });
  assert.ok(Math.abs(r.price - 3042943.65) < 0.5);
  assert.ok(Math.abs(r.payment - 28000) < 0.01);
});

test('existing debts and property costs reduce the payment', () => {
  // 36% of 100,000 = 36,000 minus 15,000 debts = 21,000 < 28,000; minus 1,000 property costs = 20,000
  const r = afford({ income: 100000, debts: 15000, down: 0, rate: 0, years: 10, costs: 1000, frontPct: 28, backPct: 36, ltv: 100 });
  assert.equal(r.limit, 'debts');
  assert.equal(r.maxPayment, 20000);
  assert.equal(r.price, 2400000);
});

test('down payment caps the price when the bank finances only 75%', () => {
  // 300,000 / (1 - 0.75) = 1,200,000; loan 900,000 = 7,500 a month over 120 months at 0%
  const r = spec.compute({ ...base, down: '300,000', ltv: '75' });
  assert.equal(r.items[0].value, 'Rs 1,200,000');
  assert.equal(r.items[1].value, 'Rs 900,000 (75.0% of price)');
  assert.equal(r.items[2].value, 'Rs 7,500');
  assert.match(r.items[7].value, /down payment/);
});

test('debts above the limit leave only the down payment', () => {
  const r = spec.compute({ ...base, debts: '50,000', down: '1,000,000' });
  assert.equal(r.items[0].value, 'Rs 1,000,000');
  assert.equal(r.items[2].value, 'Rs 0');
  assert.match(r.items[7].value, /nothing for a loan payment/);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => spec.compute({ ...base, income: 'a lot' }), /valid number/);
  assert.throws(() => spec.compute({ ...base, income: '0' }), /greater than 0/);
  assert.throws(() => spec.compute({ ...base, years: '2.5' }), /whole number/);
  assert.throws(() => spec.compute({ ...base, ltv: '120' }), /at most 100/);
  assert.throws(() => spec.compute({ ...base, debts: '-5' }), /at least 0/);
});
