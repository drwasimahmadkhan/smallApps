const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const form = { goal: '500,000', saved: '50,000', date: '2028-01-01', rate: '0', today: '2026-01-01' };

test('no return: simple division', () => { assert.equal(app.needed(1200, 0, 12, 0), 100); });
test('existing savings reduce the gap', () => { assert.equal(app.needed(1200, 600, 12, 0), 50); });
test('with return the deposit grows exactly to the goal', () => {
  const p = app.needed(10000, 0, 24, 6), r = 0.005;
  let b = 0; for (let i = 0; i < 24; i++) b = b * (1 + r) + p;
  assert.ok(Math.abs(b - 10000) < 1e-6);
});
test('already reached needs nothing', () => { assert.equal(app.needed(100, 200, 5, 0), 0); });
test('months until rounds a part month up', () => { assert.equal(app.monthsUntil('2026-01-15', '2026-07-15'), 6); assert.equal(app.monthsUntil('2026-01-15', '2026-07-16'), 7); });
test('defaults by hand: (500,000 - 50,000) / 24 months = 18,750', () => {
  const r = app.spec.compute(form);
  assert.equal(r.items[0].value, '18,750.00');
  assert.equal(r.items[1].value, '24');
  assert.equal(r.items[2].value, '10.0%');
  assert.equal(r.table.rows[23][2], '500,000.00');
});
test('6% a year: 50,000 grows to 56,357.99 so 17,444.27/month is enough', () => {
  const r = app.spec.compute({ ...form, rate: '6' });
  assert.equal(r.items[0].value, '17,444.27');
  assert.equal(r.items[3].value, '418,662.59');
});
test('rejects past dates, bad dates and bad amounts', () => {
  assert.throws(() => app.monthsUntil('2026-05-01', '2026-01-01'), /after today/);
  assert.throws(() => app.spec.compute({ ...form, date: '2026-02-30' }), /real calendar date/);
  assert.throws(() => app.spec.compute({ ...form, goal: '-1' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...form, date: '2200-01-01' }), /100 years/);
});
