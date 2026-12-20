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
test('months until counts only whole months: deposits on 15 Feb to 15 Jul all fall before 16 Jul', () => {
  assert.equal(app.monthsUntil('2026-01-15', '2026-07-15'), 6);
  assert.equal(app.monthsUntil('2026-01-15', '2026-07-16'), 6); // a 7th deposit on 15 Aug would be after the target
  assert.equal(app.monthsUntil('2026-01-15', '2026-08-14'), 6);
  assert.equal(app.monthsUntil('2026-01-15', '2026-01-25'), 1); // under a month: save the gap in one go
});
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
  assert.equal(r.items[4].value, '500,000.00');
  assert.equal(r.items[5].value, '31,337.41'); // 500,000 − 50,000 − 418,662.59
});
test('savings already above the goal keep growing in the plan; the balance is not capped at the goal', () => {
  // 600,000 at 6% for 24 months: 600,000 × 1.005^24 = 676,295.87; no deposits needed
  const r = app.spec.compute({ ...form, saved: '600,000', rate: '6' });
  assert.equal(r.items[0].value, '0.00');
  assert.equal(r.items[3].value, '0.00');
  assert.equal(r.items[4].value, '676,295.87');
  assert.equal(r.items[5].value, '76,295.87');
  assert.equal(r.table.rows[23][2], '676,295.87');
  assert.match(r.note, /already have enough/);
});
test('rejects past dates, bad dates and bad amounts', () => {
  assert.throws(() => app.monthsUntil('2026-05-01', '2026-01-01'), /after today/);
  assert.throws(() => app.spec.compute({ ...form, date: '2026-02-30' }), /real calendar date/);
  assert.throws(() => app.spec.compute({ ...form, goal: '-1' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...form, date: '2200-01-01' }), /100 years/);
  assert.throws(() => app.spec.compute({ ...form, saved: 'fifty' }), /valid number/);
  assert.throws(() => app.spec.compute({ ...form, rate: '60' }), /at most 50/);
});
