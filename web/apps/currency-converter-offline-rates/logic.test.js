const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const RATES = 'USD = 280\nEUR = 305\nGBP = 355\nSAR = 74.6';
const base = { amount: '100', from: 'USD', to: 'PKR', base: 'PKR', rates: RATES, margin: '0' };

test('hand-checked: 100 USD at 280 = 28,000 PKR, and back', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, '28,000.00 PKR');
  assert.equal(r.items[1].value, '1 USD = 280 PKR');
  // 1 / 280 = 0.003571428...
  assert.equal(r.items[2].value, '1 PKR = 0.0035714286 USD');
  const back = app.spec.compute({ ...base, amount: '28,000', from: 'pkr', to: 'usd' });
  assert.equal(back.items[0].value, '100.00 USD');
});

test('cross rate through the base: 100 USD = 100 x 280 / 305 = 91.80 EUR', () => {
  const r = app.spec.compute({ ...base, to: 'EUR' });
  assert.equal(r.items[0].value, '91.80 EUR');
  assert.equal(r.items[1].value, '1 USD = 0.918033 EUR');
  // table: every currency, sorted
  assert.deepEqual(r.table.rows.map(x => x[0]), ['EUR', 'GBP', 'PKR', 'SAR', 'USD']);
  assert.deepEqual(r.table.rows[3], ['SAR', '375.34', '3.7534']);
});

test('margin comes off the result', () => {
  // 28,000 less 1.5% = 27,580; margin 420
  const r = app.spec.compute({ ...base, margin: '1.5' });
  assert.equal(r.items[0].value, '27,580.00 PKR');
  assert.equal(r.items[1].value, '28,000.00 PKR (margin 420.00 PKR)');
});

test('rates accept several spellings', () => {
  const m = app.parseRates('1 USD = 280 PKR\nEUR: 305\nGBP 355 # pound\n\nPKR = 1', 'PKR');
  assert.deepEqual([...m.entries()], [['PKR', 1], ['USD', 280], ['EUR', 305], ['GBP', 355]]);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, amount: 'abc' }), /valid number for Amount/);
  assert.throws(() => app.spec.compute({ ...base, to: 'JPY' }), /JPY is not in your rates/);
  assert.throws(() => app.spec.compute({ ...base, from: 'dollar' }), /3-letter currency code/);
  assert.throws(() => app.spec.compute({ ...base, rates: 'USD = 280\nUSD = 281' }), /listed twice/);
  assert.throws(() => app.spec.compute({ ...base, rates: 'USD = 0' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...base, rates: 'USD = 280 EUR' }), /must be in PKR/);
  assert.throws(() => app.spec.compute({ ...base, rates: 'USD = 0x20' }), /valid number/);
});
