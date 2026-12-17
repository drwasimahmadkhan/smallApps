const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, unitEconomics } = require('./logic.js');
const costs = [
  { name: 'Materials', amount: '400', kind: 'amount' },
  { name: 'Packaging', amount: '50', kind: 'amount' },
  { name: 'Delivery', amount: '150', kind: 'amount' },
  { name: 'Payment fee', amount: '2', kind: 'pct' }
];
const form = { price: '1,000', costs, fixed: '190,000', units: '800' };

test('by hand: variable 400 + 50 + 150 + 2% of 1,000 = 620, contribution 380 (38%), break-even 500 units', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '380.00');
  assert.equal(r.items[1].value, '38.00%');
  assert.equal(r.items[2].value, '620.00');
  assert.equal(r.items[3].value, '500');
});

test('at 800 units: profit 800 x 380 - 190,000 = 114,000; full cost 620 + 237.50 = 857.50; 142.50 a unit', () => {
  const r = spec.compute(form);
  assert.equal(r.items[4].value, '114,000.00');
  assert.equal(r.items[5].value, '857.50');
  assert.equal(r.items[6].value, '142.50');
  assert.deepEqual(r.table.rows[4], ['Payment fee', '−20.00', '2.00%']);
  assert.deepEqual(r.table.rows[6], ['Share of fixed costs', '−237.50', '23.75%']);
});

test('break-even rounds up, loss below it, and a unit that loses money never breaks even', () => {
  assert.equal(spec.compute({ ...form, fixed: '190,001' }).items[3].value, '501');
  const low = spec.compute({ ...form, units: '300' });
  assert.equal(low.items[4].label, 'Monthly loss at this volume');
  assert.equal(low.items[4].value, '76,000.00'); // 300 x 380 = 114,000 - 190,000
  const bad = unitEconomics(500, [{ name: 'x', amount: 600, kind: 'amount' }], 1000, 10);
  assert.equal(bad.breakEven, null);
  assert.equal(spec.compute({ ...form, price: '500' }).items[3].value, 'never: the price does not cover variable costs');
});

test('zero units and no fixed costs do not divide by zero', () => {
  const r = spec.compute({ ...form, units: '0', fixed: '' });
  assert.equal(r.items[3].value, '0');
  assert.equal(r.items[5].value, '—');
  assert.ok(!JSON.stringify(r).includes('NaN') && !JSON.stringify(r).includes('Infinity'));
});

test('refuses bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, price: 'one thousand' }), /valid number for Selling price/);
  assert.throws(() => spec.compute({ ...form, costs: [{ name: 'Fee', amount: '150', kind: 'pct' }] }), /at most 100/);
  assert.throws(() => spec.compute({ ...form, costs: [{ name: 'Fee', amount: '5', kind: 'per kg' }] }), /type for Fee/);
  assert.throws(() => spec.compute({ ...form, units: '10.5' }), /whole number/);
  assert.throws(() => spec.compute({ ...form, fixed: '-1' }), /at least 0/);
});
