const test = require('node:test');
const assert = require('node:assert/strict');
const { breakEven, spec } = require('./logic.js');
const form = { fixed: '350,000', price: '1,200', variable: '700', target: '100,000', expected: '800' };

test('units = fixed / (price - cost)', () => {
  assert.equal(breakEven(1000, 30, 20).units, 100);
  assert.equal(breakEven(1000, 30, 20, 500).units, 150);
});
test('defaults by hand: 350,000 / 500 = 700 units, 840,000 sales; 900 units for 100,000 profit; 50,000 profit at 800', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '700');
  assert.equal(r.items[1].value, '840,000.00');
  assert.equal(r.items[2].value, '500.00 (41.7%)');
  assert.equal(r.items[3].value, '900');
  assert.equal(r.items[4].label, 'Profit at 800 units');
  assert.equal(r.items[4].value, '50,000.00');
});
test('rounds part units up and reports a loss', () => {
  const r = spec.compute({ fixed: '1000', price: '30', variable: '23', target: '', expected: '100' });
  assert.equal(r.items[0].value, '143'); // 1000 / 7 = 142.86
  assert.match(r.items[3].label, /Loss/);
  assert.equal(r.items[3].value, '300.00');
});
test('zero fixed costs break even at zero units', () => { assert.equal(spec.compute({ ...form, fixed: '0' }).items[0].value, '0'); });
test('rejects no margin, negative and bad input', () => {
  assert.throws(() => breakEven(1, 10, 10), /higher/);
  assert.throws(() => spec.compute({ ...form, target: '-5' }), /at least 0/);
  assert.throws(() => spec.compute({ ...form, expected: 'many' }), /valid number/);
  assert.throws(() => spec.compute({ ...form, price: '0' }), /greater than 0/);
});

test('re-audit: lakh commas, hex and stray commas, margin of safety by hand', () => {
  // 3,50,000 is 350,000 written the South Asian way
  assert.equal(spec.compute({ ...form, fixed: '3,50,000' }).items[0].value, '700');
  assert.throws(() => spec.compute({ ...form, price: '0x4B0' }), /valid number for Price/);
  assert.throws(() => spec.compute({ ...form, variable: '7,0' }), /valid number for Cost per unit/);
  // expected 800, break-even 700: safety margin 100 units = 100 / 800 = 12.5%
  assert.equal(spec.compute(form).items[5].value, '100 units (12.5% of expected sales)');
  assert.equal(spec.compute({ ...form, expected: '650' }).items[5].value, 'none: 50 more units needed to break even');
});
