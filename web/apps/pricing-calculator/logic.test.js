const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, priceBeforeTax, roundUp } = require('./logic.js');
const form = { cost: '800', extra: '200', basis: 'margin', pct: '25', fee: '0', tax: '18', round: '10' };

test('25% margin on a cost of 1,000 is 1,000 / 0.75 = 1,333.33; 25% markup is 1,250', () => {
  assert.equal(Math.round(priceBeforeTax(1000, 'margin', 25, 0) * 100) / 100, 1333.33);
  assert.equal(priceBeforeTax(1000, 'markup', 25, 0), 1250);
  // a 10% fee: 1,000 / (1 - 0.25 - 0.10) = 1,538.46
  assert.equal(Math.round(priceBeforeTax(1000, 'margin', 25, 10) * 100) / 100, 1538.46);
});

test('defaults by hand: 1,333.33 + 18% = 1,573.33, rounded up to 1,580', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '1,580.00');
  assert.equal(r.items[1].value, '1,338.98'); // 1,580 / 1.18
  assert.equal(r.items[2].value, '241.02');
  assert.equal(r.items[3].value, '338.98');
  assert.equal(r.items[4].value, '25.32%');
  assert.deepEqual(r.table.rows[5], ['Price with tax', '1,573.33', '1,580.00']);
});

test('no rounding keeps the exact margin; fee row appears and is paid from the price', () => {
  const r = spec.compute({ ...form, round: '0', tax: '0', fee: '10' });
  assert.equal(r.items[0].value, '1,538.46');
  assert.equal(r.items[3].label, 'Fee (10%)');
  assert.equal(r.items[3].value, '153.85');
  assert.equal(r.items[4].value, '384.62'); // 25% of 1,538.46
  assert.equal(r.items[5].value, '25.00%');
});

test('round up never rounds down and leaves exact multiples alone', () => {
  assert.equal(roundUp(1501, 50), 1550);
  assert.equal(roundUp(1500, 50), 1500);
  assert.equal(roundUp(1500.0000001, 50), 1500);
});

test('refuses impossible and bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, pct: '95', fee: '10' }), /below 100%/);
  assert.throws(() => spec.compute({ ...form, cost: 'abc' }), /valid number/);
  assert.throws(() => spec.compute({ ...form, cost: '0', extra: '0' }), /greater than 0/);
  assert.throws(() => spec.compute({ ...form, tax: '-5' }), /at least 0/);
  assert.throws(() => spec.compute({ ...form, round: '7' }), /rounding/);
  assert.throws(() => spec.compute({ ...form, basis: 'guess' }), /profit target/);
});
