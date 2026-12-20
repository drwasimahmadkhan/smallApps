const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = () => {
  const v = {};
  for (const i of app.spec.inputs) v[i.id] = JSON.parse(JSON.stringify(i.value));
  return v;
};

test('defaults by hand: 180k + 220k + 650k + 250k + 150k + 2 x 170k = 1,790,000', () => {
  const r = app.spec.compute(base());
  assert.equal(r.items[0].value, 'Rs 1,790,000');
  assert.equal(r.items[1].value, '6 lines, 7 pieces');
  assert.equal(r.items[2].value, 'Bedroom: Rs 990,000');
  assert.equal(r.items[3].value, 'Rs 290,000 (cover is 83.8% of your list)');
  assert.equal(r.items[4].value, 'Gold jewellery set (Rs 650,000) \u2014 ask your insurer to list these by name');
  assert.equal(r.items[5].value, 'Laptop, Sofa set');
  assert.match(r.note, /about 83\.8% of each claim/);
});

test('totals by category and a sum insured that is enough', () => {
  const r = app.spec.compute(Object.assign(base(), { group: 'cat', insured: '2000000', limit: '' }));
  assert.equal(r.items[2].value, 'Jewellery & gold: Rs 650,000');
  assert.deepEqual(r.bars.map(b => [b.label, b.value]), [['Jewellery & gold', 650000], ['Appliances', 560000], ['Electronics', 430000], ['Furniture', 150000]]);
  assert.equal(r.items[3].value, 'Enough: Rs 210,000 more than your list');
  assert.equal(r.items.length, 5);
});

test('table is sorted by room then value, with line totals', () => {
  const r = app.spec.compute(base());
  assert.deepEqual(r.table.rows.map(x => x[0]), ['Gold jewellery set', 'Split AC 1.5 ton', 'Refrigerator', 'LED TV 55"', 'Sofa set', 'Laptop']);
  assert.deepEqual(r.table.rows[1].slice(3, 6), ['2', '170,000', '340,000']);
  const blankRoom = app.spec.compute({ items: [{ name: 'Watch', value: '50000' }], insured: '', limit: '', group: 'room' });
  assert.equal(blankRoom.table.rows[0][1], 'Unassigned');
  assert.equal(blankRoom.items[3].value, 'Watch');
});

test('refuses bad values, quantities and options with a clear message', () => {
  const one = o => Object.assign(base(), { items: [Object.assign({ name: 'TV', room: 'Lounge', cat: 'electronics', qty: '1', value: '1000', proof: 'yes' }, o)] });
  assert.throws(() => app.spec.compute(one({ value: '' })), /valid number for value of TV/);
  assert.throws(() => app.spec.compute(one({ value: '-10' })), /at least 0/);
  assert.throws(() => app.spec.compute(one({ qty: '1.5' })), /whole number/);
  assert.throws(() => app.spec.compute(one({ cat: 'cars' })), /Choose a valid category for TV/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { insured: 'lots' })), /valid number for the sum insured/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { group: 'colour' })), /Choose a valid way to total/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { items: [] })), /at least one item/);
});
