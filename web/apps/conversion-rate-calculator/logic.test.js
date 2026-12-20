const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, funnel } = require('./logic.js');
const steps = [{ name: 'Added to cart', count: '1,200' }, { name: 'Reached checkout', count: '400' }];
const form = { visitors: '10,000', steps, sales: '250', revenue: '1,000,000', target: '3' };

test('defaults by hand: 250 / 10,000 = 2.5%, AOV 4,000, 100 per visitor, 300 sales at 3% = 1,200,000', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '2.50%');
  assert.equal(r.items[1].value, '40.0');
  assert.equal(r.items[2].value, '9,750');
  assert.equal(r.items[3].value, '4,000.00');
  assert.equal(r.items[4].value, '100.00');
  assert.equal(r.items[5].value, '300 (50 more)');
  assert.equal(r.items[6].value, '1,200,000.00');
});

test('funnel steps: cart 12%, checkout 33.33% of cart, sales 62.5% of checkout; weakest step is visitors to cart (12%)', () => {
  const r = spec.compute(form);
  assert.deepEqual(r.table.rows[1], ['Added to cart', '1,200', '12.00%', '12.00%', '8,800']);
  assert.deepEqual(r.table.rows[2], ['Reached checkout', '400', '33.33%', '4.00%', '800']);
  assert.deepEqual(r.table.rows[3], ['Sales', '250', '62.50%', '2.50%', '150']);
  assert.match(r.note, /"Added to cart", where 12.00%/);
  assert.equal(funnel([{ name: 'a', count: 0 }, { name: 'b', count: 0 }])[1].fromPrev, 0);
});

test('optional fields blank, no middle steps, zero sales, target below current', () => {
  const r = spec.compute({ visitors: '500', steps: [], sales: '0', revenue: '', target: '' });
  assert.equal(r.items[0].value, '0.00%');
  assert.equal(r.items[1].value, 'no sales yet');
  assert.equal(r.items.length, 3);
  const lower = spec.compute({ ...form, target: '1' });
  assert.equal(lower.items[5].value, '100 (150 fewer)');
});

test('refuses impossible and bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, sales: '20,000' }), /cannot be more than/);
  assert.throws(() => spec.compute({ ...form, steps: [{ name: 'Cart', count: '50' }] }), /Sales \(250\) cannot be more than Cart/);
  assert.throws(() => spec.compute({ ...form, visitors: '0' }), /at least 1/);
  assert.throws(() => spec.compute({ ...form, visitors: 'lots' }), /valid number/);
  assert.throws(() => spec.compute({ ...form, sales: '0', steps: [] }), /sales are 0/);
  assert.throws(() => spec.compute({ ...form, target: '120' }), /at most 100/);
});
