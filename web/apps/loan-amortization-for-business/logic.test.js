const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, schedule } = require('./logic.js');
const L = require('../../shared/lib.js');
const form = { amount: '1,200,000', rate: '12', years: '1', freq: '1', grace: '0', first: '2027-01-31', fee: '1' };

test('monthly: 1,200,000 at 12% for 12 months = 106,618.55 (1% a month, factor 0.0888488)', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '106,618.55');
  assert.equal(r.items[2].value, '12,000.00');
  // first row: interest 1% of 1,200,000 = 12,000, principal 94,618.55
  assert.deepEqual(r.table.rows[0], [1, '2027-01-31', '106,618.55', '94,618.55', '12,000.00', '1,105,381.45']);
  assert.equal(r.table.rows[11][5], '0.00');
});

test('dates step by calendar month and clamp month ends: 31 Jan, 28 Feb, 31 Mar ... 31 Dec', () => {
  const r = spec.compute(form);
  assert.equal(r.table.rows[1][1], '2027-02-28');
  assert.equal(r.table.rows[2][1], '2027-03-31');
  assert.equal(r.items[5].value, '2027-12-31');
});

test('quarterly with grace: 1,000,000 at 16% for 2 years = 8 quarters at 4%; 2 interest-only of 40,000, then 190,761.90', () => {
  const s = schedule(1000000, 16, 8, 4, 2);
  assert.equal(Math.round(s.installment * 100) / 100, 190761.9);
  assert.equal(s.rows[0].payment, 40000);
  assert.equal(s.rows[1].principal, 0);
  assert.equal(s.rows[7].balance, 0);
  const r = spec.compute({ amount: '1,000,000', rate: '16', years: '2', freq: '3', grace: '2', first: '2027-03-31', fee: '' });
  assert.equal(r.items[1].label, 'Interest-only installment (first 2)');
  assert.equal(r.items[1].value, '40,000.00');
  assert.equal(r.table.rows[2][1], '2027-09-30');
  assert.equal(r.table.rows.length, 8);
});

test('no grace, quarterly 8 x 4%: 148,527.83 each (annuity factor 6.732745); zero interest splits evenly', () => {
  assert.equal(Math.round(schedule(1000000, 16, 8, 4, 0).installment * 100) / 100, 148527.83);
  assert.equal(schedule(1200, 0, 12, 12, 0).installment, 100);
});

test('interest is split by calendar year', () => {
  const r = spec.compute({ ...form, first: '2027-07-31' });
  assert.match(r.items[6].value, /^2027: [\d,.]+; 2028: [\d,.]+$/);
  // total interest is 12 x 106,618.55 - 1,200,000 = 79,422.60, give or take the last row's paisa
  const money = t => Number(t.replace(/,/g, ''));
  const total = money(r.items[1].value);
  assert.ok(Math.abs(total - 79422.6) < 0.06);
  const [a, b] = r.items[6].value.match(/[\d,]+\.\d\d/g).map(money);
  assert.equal(Math.round((a + b) * 100) / 100, total);
  // the printed schedule adds up exactly: installments sum to the total repaid
  const sum = r.table.rows.reduce((t, row) => t + Math.round(money(row[2]) * 100), 0) / 100;
  assert.equal(L.fmt(sum), r.items[4].value);
  // Jul-Dec 2027 is the first half of the loan, so it carries more than half of the interest
  assert.ok(a > b);
});

test('refuses bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, amount: 'five million' }), /valid number/);
  assert.throws(() => spec.compute({ ...form, years: '1.1' }), /whole number of monthly installments/);
  assert.throws(() => spec.compute({ ...form, grace: '12' }), /shorter than the loan/);
  assert.throws(() => spec.compute({ ...form, first: '2027-02-30' }), /not a real calendar date/);
  assert.throws(() => spec.compute({ ...form, freq: '2' }), /installment frequency/);
  assert.throws(() => spec.compute({ ...form, rate: '-1' }), /at least 0/);
});
