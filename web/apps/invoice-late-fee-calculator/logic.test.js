const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const base = { amount: '100,000', due: '2026-01-01', paid: '2026-03-02', grace: '0', flat: '2,000', flatType: 'amount', rate: '18', ratePer: 'year', fromGrace: false };

test('hand-checked: 100,000 paid 60 days late at 18% a year plus 2,000 fee', () => {
  // Jan 1 -> Mar 2 = 31 + 28 + 1 = 60 days; 100,000 x 0.18 x 60/365 = 2,958.90
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, '104,958.90');
  assert.equal(r.items[1].value, '60 days late');
  assert.equal(r.items[3].value, '2,958.90');
  assert.equal(r.items[3].label, 'Interest (60 days at 18% a year)');
  // projection: 30 days late -> paid 2026-01-31, interest 1,479.45, total 103,479.45
  assert.deepEqual(r.table.rows[1], ['30', '2026-01-31', '2,000.00', '1,479.45', '103,479.45']);
});

test('grace period: nothing within it, and interest can start after it', () => {
  const inside = app.spec.compute({ ...base, paid: '2026-01-10', grace: '10' });
  assert.equal(inside.items[0].value, '100,000.00');
  assert.match(inside.items[1].value, /9 days late, within the 10-day grace period/);
  // 9 days late, grace 5, interest from end of grace: 4 days -> 197.26, plus 2,000
  const after = app.spec.compute({ ...base, paid: '2026-01-10', grace: '5', fromGrace: true });
  assert.equal(after.items[3].value, '197.26');
  assert.equal(after.items[0].value, '102,197.26');
});

test('monthly rate and percent fee (1.5% a month = 18% a year)', () => {
  // Feb 1 -> Mar 3 2026 = 30 days; 50,000 x 0.18 x 30/365 = 739.73; fee 2% = 1,000
  const r = app.spec.compute({ ...base, amount: '50000', due: '2026-02-01', paid: '2026-03-03', flat: '2', flatType: 'pct', rate: '1.5', ratePer: 'month' });
  assert.equal(r.items[2].value, '1,000.00');
  assert.equal(r.items[3].value, '739.73');
  assert.equal(r.items[0].value, '51,739.73');
});

test('paid early or on time owes only the invoice', () => {
  const r = app.spec.compute({ ...base, paid: '2025-12-29' });
  assert.equal(r.items[1].value, 'Paid 3 days early');
  assert.equal(r.items[0].value, '100,000.00');
  assert.equal(app.spec.compute({ ...base, paid: '2026-01-01' }).items[1].value, 'Paid on the due date');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, amount: 'lots' }), /valid number for Invoice amount/);
  assert.throws(() => app.spec.compute({ ...base, due: '2026-02-30' }), /not a real calendar date/);
  assert.throws(() => app.spec.compute({ ...base, rate: '-5' }), /at least 0/);
  assert.throws(() => app.spec.compute({ ...base, grace: '2.5' }), /whole number/);
  assert.throws(() => app.spec.compute({ ...base, flat: '120', flatType: 'pct' }), /at most 100/);
});
