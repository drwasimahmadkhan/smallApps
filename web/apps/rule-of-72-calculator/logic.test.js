const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const base = { rate: '12', amount: '100,000', compounding: 'yearly', rule: '72', target: '6' };

test('hand-checked at 12% yearly: rule says 6 years, exact ln2/ln1.12 = 6.116', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, '6.00 years');
  assert.equal(r.items[1].value, '6.12 years (about 6 years 1 month)');
  // (6 - 6.11626) / 6.11626 = -1.9%
  assert.equal(r.items[2].value, '1.9% (too short)');
  // 2^(1/6) - 1 = 12.246%
  assert.equal(r.items[3].value, '12.25% exact, 12.00% by the rule');
  assert.deepEqual(r.table.rows[1], ['4x', '12.23', '12.00', '400,000.00']);
});

test('8% doubles in about 9 years by both the rule and the exact formula', () => {
  assert.equal(Math.round(app.yearsToGrow(8, 1, 2) * 1000) / 1000, 9.006);
  const r = app.spec.compute({ ...base, rate: '8' });
  assert.equal(r.items[0].value, '9.00 years');
  assert.equal(r.items[1].value, '9.01 years (about 9 years 0 months)');
});

test('compounding more often doubles sooner; continuous matches ln 2 / r', () => {
  // monthly 12%: ln2 / (12 ln 1.01) = 5.805 years
  assert.equal(Math.round(app.yearsToGrow(12, 12, 2) * 1000) / 1000, 5.805);
  // continuous 10%: ln2 / 0.10 = 6.931 years; rate to double in 10 years = 6.931%
  assert.equal(Math.round(app.yearsToGrow(10, 0, 2) * 1000) / 1000, 6.931);
  assert.equal(Math.round(app.rateToDouble(10, 0) * 1000) / 1000, 6.931);
});

test('rule of 70 and month rounding', () => {
  const r = app.spec.compute({ ...base, rate: '7', rule: '70' });
  assert.equal(r.items[0].value, '10.00 years');
  assert.equal(app.yearsMonths(4.99), 'about 5 years 0 months');
  assert.equal(app.yearsMonths(1.5), 'about 1 year 6 months');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, rate: '0' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...base, rate: '-3' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...base, rate: 'ten' }), /valid number for Annual return/);
  assert.throws(() => app.spec.compute({ ...base, rate: '500' }), /at most 100/);
  assert.throws(() => app.spec.compute({ ...base, target: '0' }), /greater than 0/);
});
