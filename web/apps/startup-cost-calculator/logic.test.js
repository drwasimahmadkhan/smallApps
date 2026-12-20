const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, plan } = require('./logic.js');
const costs = [
  { item: 'Shop renovation', amount: '500,000', kind: 'once' },
  { item: 'Equipment', amount: '200,000', kind: 'once' },
  { item: 'Rent', amount: '80,000', kind: 'monthly' },
  { item: 'Salaries', amount: '120,000', kind: 'monthly' }
];
const form = { costs, months: '6', buffer: '10', funds: '1,500,000' };

test('defaults by hand: 700,000 once + 200,000 x 6 = 1,900,000, +10% = 2,090,000, gap 590,000', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '2,090,000.00');
  assert.equal(r.items[1].value, '700,000.00');
  assert.equal(r.items[2].value, '200,000.00');
  assert.equal(r.items[3].value, '1,200,000.00');
  assert.equal(r.items[4].value, '190,000.00');
  assert.equal(r.items[5].label, 'Funding gap (still to raise)');
  assert.equal(r.items[5].value, '590,000.00');
  assert.equal(r.items[6].value, '4.0'); // (1,500,000 - 700,000) / 200,000
});

test('enough money shows the spare amount; table lists monthly costs times months', () => {
  const r = spec.compute({ ...form, funds: '3,000,000' });
  assert.equal(r.items[5].label, 'Spare money after the plan');
  assert.equal(r.items[5].value, '910,000.00');
  assert.deepEqual(r.table.rows[2], ['Rent', 'Monthly', '80,000.00', '480,000.00']);
  assert.deepEqual(r.table.rows[5], ['Total', '', '', '2,090,000.00']);
});

test('edge cases: funds below one-time costs, no monthly costs, zero months', () => {
  assert.equal(spec.compute({ ...form, funds: '600,000' }).items[6].value, 'none: not enough for the one-time costs');
  const once = spec.compute({ ...form, costs: [{ item: 'Laptop', amount: '250,000', kind: 'once' }], buffer: '0' });
  assert.equal(once.items[0].value, '250,000.00');
  assert.equal(once.items[6].value, 'no monthly costs entered');
  assert.equal(plan([{ amount: 100, kind: 'monthly' }], 0, 0, 0).needed, 0);
});

test('refuses bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, costs: [{ item: 'Rent', amount: 'eighty', kind: 'monthly' }] }), /valid number for Rent amount/);
  assert.throws(() => spec.compute({ ...form, months: '2.5' }), /whole number/);
  assert.throws(() => spec.compute({ ...form, months: '-1' }), /at least 0/);
  assert.throws(() => spec.compute({ ...form, costs: [{ item: 'X', amount: '5', kind: 'weekly' }] }), /type for X/);
  assert.throws(() => spec.compute({ ...form, costs: [] }), /at least one cost/);
});
