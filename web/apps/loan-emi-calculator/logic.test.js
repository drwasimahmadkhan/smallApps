const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const L = require('../../shared/lib.js');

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

test('hand-checked: 500,000 at 12% for 12 months = 44,424.39; defaults give 22,244.45 and 334,666.80 interest', () => {
  assert.equal(Math.round(app.emi(500000, 12, 12) * 100) / 100, 44424.39);
  const r = app.spec.compute({ amount: '1,000,000', rate: '12', tenure: '5', unit: 'years' });
  assert.equal(r.items[0].value, '22,244.45');
  // 59 installments of 22,244.45 plus a last one of 22,244.25 (paisa rounding, checked with exact decimal arithmetic)
  assert.equal(r.items[1].value, '334,666.80');
  assert.equal(r.items[3].value, '60 (the last one is 22,244.25 to settle rounding)');
  // first month: interest 1% of 1,000,000 = 10,000, principal 12,244.45
  assert.deepEqual(r.table.rows[0].slice(0, 4), [1, '22,244.45', '12,244.45', '10,000.00']);
});

test('rejects zero, negative and absurd amounts', () => {
  assert.throws(() => app.spec.compute({ amount: '0', rate: '10', tenure: '1', unit: 'years' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ amount: '1000', rate: '-1', tenure: '1', unit: 'years' }), /at least 0/);
  assert.throws(() => app.spec.compute({ amount: '1e20', rate: '10', tenure: '1', unit: 'years' }), /at most/);
});

test('flat rate by hand: 1,000,000 at 12% flat for 5 years = 600,000 interest, 26,666.67 a month (re-audit addition)', () => {
  const r = app.spec.compute({ amount: '1,000,000', rate: '12', tenure: '5', unit: 'years', rateType: 'flat' });
  assert.deepEqual(r.items.slice(0, 3).map(i => i.value), ['26,666.67', '600,000.00', '1,600,000.00']);
  assert.deepEqual(r.table.rows[0], [1, '26,666.67', '16,666.67', '10,000.00', '983,333.33']);
  assert.deepEqual(r.table.rows[59], [60, '26,666.47', '16,666.47', '10,000.00', '0.00']); // 1,000,000 - 59 x 16,666.67
  assert.match(r.note, /Flat rate/);
});

test('schedule rows add up to the totals to the paisa; 1,000 over 3 months at 0% is 333.33, 333.33, 333.34', () => {
  const rows = app.schedule(1000, 0, 3);
  assert.deepEqual(rows.map(r => r.payment), [333.33, 333.33, 333.34]);
  const r = app.spec.compute({ amount: '250,000', rate: '17.5', tenure: '2.5', unit: 'years' });
  const sum = col => r.table.rows.reduce((a, x) => a + Math.round(Number(x[col].replace(/,/g, '')) * 100), 0) / 100;
  assert.equal(L.fmt(sum(2)), '250,000.00');
  assert.equal(L.fmt(sum(3)), r.items[1].value);
  assert.equal(r.table.rows.length, 30);
});

test('refuses tenures that are not whole months and unknown options instead of rounding silently', () => {
  assert.throws(() => app.spec.compute({ amount: '1000', rate: '10', tenure: '1.33', unit: 'years' }), /15\.96 months/);
  assert.throws(() => app.spec.compute({ amount: '1000', rate: '10', tenure: '12.5', unit: 'months' }), /whole number/);
  assert.throws(() => app.spec.compute({ amount: '1000', rate: '10', tenure: '1', unit: 'weeks' }), /Choose a valid tenure unit/);
  assert.throws(() => app.spec.compute({ amount: '1000', rate: '10', tenure: '1', unit: 'years', rateType: 'simple' }), /Choose a valid rate type/);
});
