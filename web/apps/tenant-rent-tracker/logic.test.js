const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = o => Object.assign({ tenants: JSON.parse(JSON.stringify(app.spec.inputs[0].value)), payments: JSON.parse(JSON.stringify(app.spec.inputs[1].value)), asOf: '2026-12' }, o);

test('rent with a 10% yearly rise: 12 x 35,000 + 6 x 38,500 = 651,000 over 18 months', () => {
  assert.deepEqual(app.rentDue(35000, 10, 2025 * 12 + 6, 2026 * 12 + 11), { months: 18, total: 651000, now: 38500 });
  assert.deepEqual(app.rentDue(10000, 5, 0, 35), { months: 36, total: 120000 + 126000 + 132300, now: 11025 });
  assert.equal(app.rentDue(10000, 5, 10, 9).months, 0);
});

test('defaults up to December 2026, worked by hand', () => {
  const r = app.spec.compute(base());
  assert.deepEqual(r.table.rows[0], ['Flat 1 - Kashif', 'Rs 38,500', '18', 'Rs 651,000', 'Rs 612,500', 'Owes Rs 38,500 (1.0 month)']);
  assert.deepEqual(r.table.rows[1], ['Flat 2 - Naila', 'Rs 28,000', '10', 'Rs 280,000', 'Rs 280,000', 'Paid up']);
  assert.deepEqual(r.table.rows[2], ['Shop - Rehman Traders', 'Rs 60,000', '3', 'Rs 180,000', 'Rs 240,000', 'Rs 60,000 paid in advance']);
  assert.equal(r.items[0].value, 'Rs 38,500');
  assert.equal(r.items[1].value, 'Flat 1 - Kashif');
  assert.equal(r.items[3].value, 'Rs 1,132,500 of Rs 1,111,000 due');
});

test('payments after the chosen month are left out; a tenancy that has not started yet', () => {
  const r = app.spec.compute(base({ asOf: '2026-11' }));
  assert.equal(r.table.rows[0][5], 'Paid up');
  assert.equal(r.table.rows[1][5], 'Rs 28,000 paid in advance');
  assert.equal(r.table.rows[2][5], 'Paid up');
  assert.equal(r.items[4].value, 'Rs 120,000');
  const early = app.spec.compute(base({ asOf: '2026-09' }));
  assert.equal(early.table.rows[2][5], 'Starts Oct 2026');
  assert.equal(early.table.rows[2][2], '0');
});

test('refuses unknown tenants, duplicates, bad months and bad amounts', () => {
  assert.throws(() => app.spec.compute(base({ payments: [{ tenant: 'Flat 9', date: '2026-01-01', amount: '100' }] })), /"Flat 9" is not in the tenants list/);
  assert.throws(() => app.spec.compute(base({ tenants: [{ name: 'A', rent: '1', start: '2026-01' }, { name: 'a', rent: '1', start: '2026-01' }] })), /Two tenants are called "a"/);
  assert.throws(() => app.spec.compute(base({ asOf: 'Dec 2026' })), /YYYY-MM/);
  assert.throws(() => app.spec.compute(base({ payments: [{ tenant: 'Flat 2 - Naila', date: '2026-01-01', amount: '-5' }] })), /greater than 0/);
  assert.throws(() => app.spec.compute(base({ tenants: [{ name: 'A', rent: 'ten', start: '2026-01' }] })), /valid number for the rent for A/);
  assert.throws(() => app.spec.compute(base({ tenants: [{ name: 'A', rent: '10', start: '2026-01', rise: '150' }], payments: [] })), /at most 100/);
  assert.throws(() => app.spec.compute(base({ tenants: [] })), /at least one tenant/);
});
