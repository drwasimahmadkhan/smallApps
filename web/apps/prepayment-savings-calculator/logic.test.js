const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const form = { balance: '1,000,000', rate: '12', months: '60', lump: '200,000', extra: '0', charge: '0', mode: 'tenure' };

test('smaller instalment: prepaying 20% cuts EMI and interest by exactly 20%', () => {
  const r = app.spec.compute({ ...form, mode: 'emi' });
  // EMI = 1,000,000 x 0.01 x 1.01^60 / (1.01^60 - 1) = 22,244.4477; interest 60 x EMI - 1,000,000 = 334,666.86.
  // Prepaying 200,000: EMI x 0.8 = 17,795.56 and 20% of the interest, 66,933.37, is saved.
  assert.equal(r.items[5].value, '17,795.56');
  assert.equal(r.items[0].value, '66,933.37');
  assert.equal(r.items[4].value, '0');
});

test('shorter loan: 800,000 left at 1% a month with 22,244.45 EMI takes 45 months', () => {
  const r = app.spec.compute(form);
  // n = -ln(1 - 0.01 x 800,000 / 22,244.45) / ln(1.01) = 44.80, so 45 payments, 15 saved.
  assert.equal(r.items[3].value, '45 months (3 yrs 9 mo)');
  assert.equal(r.items[4].value, '15');
  // Interest ~ 22,244.45 x 44.795 - 800,000 = 196,440 (the last part-payment adds a little).
  const after = Number(r.table.rows[2][2].replace(/,/g, ''));
  assert.ok(Math.abs(after - 196440) < 100, String(after));
});

test('prepayment charge is taken off the saving', () => {
  const r = app.spec.compute({ ...form, mode: 'emi', charge: '5' });
  assert.equal(r.items[1].value, '10,000.00'); // 5% of 200,000
  const saved = Number(r.items[0].value.replace(/,/g, '')), net = Number(r.items[2].value.replace(/,/g, ''));
  assert.ok(Math.abs(saved - 10000 - net) < 0.005);
  const costly = app.spec.compute({ ...form, rate: '1', months: '6', mode: 'emi', charge: '5' });
  assert.match(costly.note, /costs you money/);
});

test('extra monthly payment at 0%: 500,000 over 50 months with 2,500 extra ends in 40 months, no interest', () => {
  const r = app.spec.compute({ balance: '500000', rate: '0', months: '50', lump: '', extra: '2500', charge: '', mode: 'tenure' });
  assert.equal(r.items[5].value, '12,500.00'); // 10,000 + 2,500
  assert.equal(r.items[3].value, '40 months (3 yrs 4 mo)'); // 500,000 / 12,500
  assert.equal(r.items[0].value, '0.00');
  assert.match(r.note, /0% interest/);
});

test('a lump sum equal to the balance clears the loan', () => {
  const r = app.spec.compute({ ...form, lump: '1,000,000' });
  assert.equal(r.items[3].value, 'Paid off today');
  assert.equal(r.items[4].value, '60');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...form, balance: 'abc' }), /valid number for Loan balance/);
  assert.throws(() => app.spec.compute({ ...form, lump: '2,000,000' }), /more than the loan balance/);
  assert.throws(() => app.spec.compute({ ...form, lump: '0', extra: '' }), /lump-sum prepayment or an extra/);
  assert.throws(() => app.spec.compute({ ...form, months: '12.5' }), /whole number/);
  assert.throws(() => app.spec.compute({ ...form, extra: 'lots' }), /valid number/);
  assert.throws(() => app.spec.compute({ ...form, charge: '-1' }), /at least 0/);
  assert.throws(() => app.spec.compute({ ...form, mode: 'x' }), /instalment or the end date/);
});
