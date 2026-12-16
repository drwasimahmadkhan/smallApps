const test = require('node:test');
const assert = require('node:assert/strict');
const { cagr, spec } = require('./logic.js');

test('doubling in 5 years: 2^(1/5) - 1 = 14.87%', () => { assert.ok(Math.abs(cagr(100, 200, 5) - 0.148698) < 1e-5); });
test('halving in 2 years: 0.5^(1/2) - 1 = -29.29%', () => { assert.ok(Math.abs(cagr(100, 50, 2) + 0.292893) < 1e-5); });
test('defaults by hand: 500,000 to 1,250,000 in 6 years = 2.5^(1/6) - 1 = 16.50%', () => {
  const r = spec.compute({ start: '500,000', end: '1,250,000', years: '6', from: '', to: '' });
  assert.equal(r.items[0].value, '16.50%');
  assert.equal(r.items[1].value, '150.00%');
  assert.equal(r.items[3].value, '4.5 years');
  assert.equal(r.table.rows[5][1], '1,250,000.00');
});
test('dates: 100 to 121 over 2021-01-01..2023-01-01 is exactly 2 years: 1.21^(1/2) - 1 = 10.00%', () => {
  const r = spec.compute({ start: '100', end: '121', years: '', from: '2021-01-01', to: '2023-01-01' });
  assert.equal(r.items[0].value, '10.00%');
  assert.equal(r.items[2].value, '2.00 years');
});
test('rejects zero values, reversed or missing dates and absurd growth', () => {
  assert.throws(() => cagr(0, 1, 1), /above zero/);
  assert.throws(() => spec.compute({ start: '1', end: '2', years: '', from: '2022-01-01', to: '2021-01-01' }), /after/);
  assert.throws(() => spec.compute({ start: '1', end: '2', years: '', from: '', to: '' }), /years, or both dates/);
  assert.throws(() => spec.compute({ start: '1', end: '1000000', years: '0.0001', from: '', to: '' }), /too large/);
});

test('re-audit: part years from dates, halving time, strict numbers and a note when both are given', () => {
  // 2024-01-01 to 2025-07-02: 1 year + 182 of 365 days (2025 is not a leap year) = 1.4986 years
  const r = spec.compute({ start: '100', end: '150', years: '', from: '2024-01-01', to: '2025-07-02' });
  assert.equal(r.items[2].value, '1.50 years');
  // halving: 100 -> 50 in 2 years halves every 2.0 years
  assert.equal(spec.compute({ start: '100', end: '50', years: '2', from: '', to: '' }).items[3].value, '2.0 years');
  assert.match(spec.compute({ start: '100', end: '121', years: '2', from: '2021-01-01', to: '' }).note, /Using the number of years you typed/);
  assert.equal(spec.compute({ start: '5,00,000', end: '12,50,000', years: '6', from: '', to: '' }).items[0].value, '16.50%');
  assert.throws(() => spec.compute({ start: '0x10', end: '100', years: '2', from: '', to: '' }), /valid number for Start value/);
  assert.throws(() => spec.compute({ start: '10', end: '100', years: '1e1', from: '', to: '' }), /valid number for Years/);
});
