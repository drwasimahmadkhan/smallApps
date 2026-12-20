const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, clv, earnedBy } = require('./logic.js');
const form = { revenue: '2,000', period: 'month', margin: '60', churn: '5', cac: '6,000' };

test('CLV by hand: 2,000 x 60% = 1,200 a month, 5% churn = 20 months, CLV 24,000', () => {
  const r = clv(2000, 60, 5);
  assert.equal(r.profit, 1200);
  assert.equal(Math.round(r.lifetime * 1e9) / 1e9, 20);
  assert.equal(Math.round(r.value), 24000);
});

test('defaults: ratio 4 : 1, 18,000 left after CAC, payback 5 months', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '24,000.00');
  assert.equal(r.items[2].value, '20.0 months (1.7 years)');
  assert.equal(r.items[3].value, '40,000.00');
  assert.equal(r.items[4].value, '4.00 : 1');
  assert.equal(r.items[5].value, '18,000.00');
  assert.equal(r.items[6].value, '5.0 months of profit');
});

test('first year: 0.95^12 = 0.54036 still active, 1,200 x (1 - 0.54036) / 0.05 = 11,031.36 earned', () => {
  assert.equal(Math.round(earnedBy(1200, 5, 12) * 100) / 100, 11031.36);
  const r = spec.compute(form);
  assert.deepEqual(r.table.rows[0], ['After 1 year', '54.0%', '11,031.36', '46.0%']);
  assert.equal(r.table.rows[4][2], '24,000.00');
});

test('yearly period and no CAC: 50,000 x 40% / 25% = 80,000 over 4 years', () => {
  const r = spec.compute({ revenue: '50,000', period: 'year', margin: '40', churn: '25', cac: '' });
  assert.equal(r.items[0].value, '80,000.00');
  assert.equal(r.items[2].value, '4.0 years');
  assert.equal(r.items.length, 4);
  assert.equal(r.table.rows[0][1], '75.0%');
});

test('refuses zero churn and bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, churn: '0' }), /no limit/);
  assert.throws(() => spec.compute({ ...form, churn: '150' }), /at most 100/);
  assert.throws(() => spec.compute({ ...form, revenue: 'two thousand' }), /valid number/);
  assert.throws(() => spec.compute({ ...form, margin: '-10' }), /at least 0/);
  assert.throws(() => spec.compute({ ...form, period: 'week' }), /period/);
});
