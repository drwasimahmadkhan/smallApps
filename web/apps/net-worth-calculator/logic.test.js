const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, total } = require('./logic.js');

test('net worth of 1,000 assets and 250 debt is 750, debt ratio 25%', () => {
  const r = spec.compute({ assets: [{ name: 'a', amount: '1,000' }, { name: 'b', amount: '' }], debts: [{ name: 'd', amount: '250' }] });
  assert.equal(r.items[0].value, '750.00'); assert.equal(r.items[3].value, '25.0%'); assert.equal(r.table.rows.length, 2);
});
test('defaults by hand: 16,150,000 assets - 4,585,000 debts = 11,565,000', () => {
  const r = spec.compute({
    assets: [{ name: 'Cash and bank', amount: '450,000' }, { name: 'House / plot', amount: '12,000,000' }, { name: 'Car', amount: '2,800,000' }, { name: 'Gold', amount: '900,000' }],
    debts: [{ name: 'Home loan', amount: '4,500,000' }, { name: 'Credit card', amount: '85,000' }] });
  assert.equal(r.items[0].value, '11,565,000.00');
  assert.equal(r.items[1].value, '16,150,000.00');
  assert.equal(r.items[2].value, '4,585,000.00');
  assert.equal(r.items[3].value, '28.4%');
});
test('total ignores blank rows', () => { assert.equal(total([{ amount: '10' }, { amount: '' }, { amount: '5.5' }]), 15.5); });
test('negative net worth with debts only (no ratio line)', () => {
  const r = spec.compute({ assets: [], debts: [{ name: 'x', amount: '5' }] });
  assert.equal(r.items[0].value, '-5.00');
  assert.equal(r.items.length, 3);
});
test('rejects empty lists, negative and non-numeric amounts', () => {
  assert.throws(() => spec.compute({ assets: [], debts: [] }), /at least one/);
  assert.throws(() => spec.compute({ assets: [{ name: 'x', amount: '-3' }], debts: [] }), /at least 0/);
  assert.throws(() => spec.compute({ assets: [{ name: 'Car', amount: 'lots' }], debts: [] }), /valid number for Car/);
});

test('re-audit: debts are drawn as negative (red) bars and each item shows its share of its side', () => {
  const r = spec.compute({ assets: [{ name: 'Gold', amount: '300' }, { name: 'Cash', amount: '100' }], debts: [{ name: 'Loan', amount: '50' }] });
  assert.deepEqual(r.bars.map(b => b.value), [300, 100, -50]);
  assert.equal(r.bars[2].display, '-50');
  assert.deepEqual(r.table.rows.map(x => x[3]), ['75.0%', '25.0%', '100.0%']);
  assert.equal(r.items[0].value, '350.00');
  assert.equal(r.items[3].value, '12.5%'); // 50 / 400
});
test('re-audit: all-zero amounts get a clear message instead of "add an item"', () => {
  assert.throws(() => spec.compute({ assets: [{ name: 'x', amount: '0' }], debts: [] }), /Every amount is 0/);
  assert.throws(() => spec.compute({ assets: [{ name: 'x', amount: '1e14' }], debts: [] }), /at most 10000000000000/);
});
