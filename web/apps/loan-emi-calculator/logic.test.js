const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

test('EMI matches the standard formula (1,000,000 at 12% for 60 months)', () => {
  assert.equal(Math.round(app.emi(1000000, 12, 60) * 100) / 100, 22244.45);
});

test('zero interest splits principal evenly', () => {
  assert.equal(app.emi(1200, 0, 12), 100);
});

test('schedule ends at zero balance and principal sums to the loan', () => {
  const rows = app.schedule(500000, 9.5, 36);
  assert.equal(rows.length, 36);
  assert.equal(rows[35].balance, 0);
  const princ = rows.reduce((a, r) => a + r.principal, 0);
  assert.ok(Math.abs(princ - 500000) < 1e-6);
});

test('compute rejects bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ amount: 'abc', rate: '10', tenure: '1', unit: 'years' }), /valid number/);
  assert.throws(() => app.spec.compute({ amount: '1000', rate: '10', tenure: '900', unit: 'years' }), /600 months/);
});

test('months unit is respected', () => {
  const r = app.spec.compute({ amount: '12000', rate: '0', tenure: '12', unit: 'months' });
  assert.equal(r.items[0].value, '1,000.00');
  assert.equal(r.table.rows.length, 12);
});
