const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, product } = require('./logic.js');
const products = [
  { name: 'Tea (1 kg)', units: '100', price: '500', cost: '300' },
  { name: 'Biscuits', units: '200', price: '100', cost: '80' },
  { name: 'Cooking oil', units: '50', price: '600', cost: '540' }
];
const form = { products, sort: 'list', target: '25' };

test('one product by hand: 100 x 500 = 50,000 revenue, 30,000 cost, 20,000 profit, 40%', () => {
  assert.deepEqual(product(100, 500, 300), { revenue: 50000, cogs: 30000, profit: 20000, margin: 0.4 });
});

test('range by hand: revenue 100,000, COGS 73,000, profit 27,000, margin 27% (not the 23.3% average)', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '27.00%');
  assert.equal(r.items[1].value, '100,000.00');
  assert.equal(r.items[2].value, '73,000.00');
  assert.equal(r.items[3].value, '27,000.00');
  assert.equal(r.items[4].value, 'Biscuits, Cooking oil');
  assert.deepEqual(r.table.rows[0], ['Tea (1 kg)', '50,000.00', '30,000.00', '20,000.00', '40.00%', '74.1%']);
  assert.deepEqual(r.table.rows[2], ['Cooking oil', '30,000.00', '27,000.00', '3,000.00', '10.00%', '11.1%']);
});

test('sorting by margin and a product sold at a loss', () => {
  const r = spec.compute({ products: products.concat([{ name: 'Rice', units: '10', price: '300', cost: '320' }]), sort: 'margin', target: '' });
  assert.deepEqual(r.table.rows.map(x => x[0]), ['Tea (1 kg)', 'Biscuits', 'Cooking oil', 'Rice']);
  assert.equal(r.items[4].label, 'Sold at a loss');
  assert.equal(r.items[4].value, 'Rice');
  assert.equal(r.table.rows[3][4], '-6.67%');
  // a loss draws an empty bar but still shows its negative margin: (3,000 - 3,200) / 3,000
  assert.equal(r.bars[3].value, 0);
  assert.equal(r.bars[3].display, '-6.7%');
});

test('zero sales give dashes instead of NaN', () => {
  const r = spec.compute({ products: [{ name: 'New item', units: '0', price: '100', cost: '60' }], sort: 'list', target: '' });
  assert.equal(r.items[0].value, '—');
  assert.equal(r.table.rows[0][4], '—');
  assert.ok(!JSON.stringify(r).includes('NaN'));
});

test('refuses bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, products: [{ name: 'Tea', units: '10', price: 'five hundred', cost: '1' }] }), /valid number for Tea selling price/);
  assert.throws(() => spec.compute({ ...form, products: [{ name: 'Tea', units: '-1', price: '5', cost: '1' }] }), /at least 0/);
  assert.throws(() => spec.compute({ ...form, products: [] }), /at least one product/);
  assert.throws(() => spec.compute({ ...form, sort: 'name' }), /valid order/);
});
