const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const items = [
  { item: 'Basmati rice', cat: 'Grocery', unit: 'kg', cost: '320', price: '' },
  { item: 'Sugar', cat: 'Grocery', unit: 'kg', cost: '145', price: '' },
  { item: 'Daal chana', cat: 'Grocery', unit: 'kg', cost: '260', price: '' },
  { item: 'Cooking oil 5 L', cat: 'Oil and ghee', unit: 'tin', cost: '2,700', price: '2,950' }];
const base = { shop: 'Madni Store', date: '2026-12-17', currency: 'Rs', items, markup: '20', round: '5', sort: 'name' };

test('hand example: 320 + 20% = 384 -> 385, 145 -> 174 -> 175, 260 -> 312 -> 315; typed price kept', () => {
  const b = app.build(base);
  assert.deepEqual(b.list.map(x => x.price), [38500, 17500, 31500, 295000]);
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, '4 in 2 categories');
  assert.equal(r.items[1].value, '3');
  assert.equal(r.items[2].value, 'Sugar Rs 175.00; Cooking oil 5 L Rs 2,950.00');
});
test('no floating-point creep: 100 + 10% rounded up to 10 is 110, not 120', () => {
  assert.equal(app.priceOf(10000, 10, 10), 11000);
  assert.equal(app.priceOf(19999, 0, 0), 19999);
  assert.equal(app.priceOf(10001, 0, 1), 10100);
});
test('printed list is grouped by category, sorted, with dotted leaders and no costs', () => {
  const r = app.spec.compute(base);
  assert.match(r.text, /^MADNI STORE\nPRICE LIST \(from 17 December 2026\)\n\nGrocery\n-------\nBasmati rice \(per kg\) \.+ Rs 385\nDaal chana \(per kg\) \.+ Rs 315\nSugar \(per kg\) \.+ Rs 175\n\nOil and ghee/);
  assert.ok(!/320|2,700/.test(r.text));
  const low = app.spec.compute({ ...base, sort: 'low' });
  assert.match(low.text, /Sugar[^\n]*\nDaal chana[^\n]*\nBasmati rice/);
});
test('nothing about cost or markup is on the page, and a typed price in paisa is kept', () => {
  const r = app.spec.compute({ ...base, items: items.concat([{ item: 'Eggs', cat: 'Dairy', unit: 'dozen', cost: '380', price: '420.50' }]) });
  assert.ok(!/320|2,700|380|20%|margin|markup/i.test(JSON.stringify(r.items) + r.text));
  assert.match(r.text, /Eggs \(per dozen\) \.+ Rs 420\.50\n/);
});
test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, items: [{ item: 'Eggs', cat: '', unit: 'dozen', cost: '', price: '' }] }), /enter a price, or a cost/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ item: 'Eggs', cost: 'cheap' }] }), /valid number for line 1 cost/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ item: 'Eggs', price: '0' }] }), /the price is 0/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ item: 'Eggs', price: '10' }, { item: 'eggs', price: '12' }] }), /listed twice/);
  assert.throws(() => app.spec.compute({ ...base, markup: '-5' }), /at least 0/);
  assert.throws(() => app.spec.compute({ ...base, round: '3' }), /valid rounding/);
  assert.throws(() => app.spec.compute({ ...base, items: [] }), /at least one item/);
});
