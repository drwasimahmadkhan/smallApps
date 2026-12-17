const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, average, needed } = require('./logic.js');
const items = [{ name: 'Assignments', value: '80', weight: '20' }, { name: 'Midterm', value: '90', weight: '30' }, { name: 'Final', value: '70', weight: '50' }];
const run = o => spec.compute(Object.assign({ items, kind: 'weighted', target: '', nextWeight: '' }, o));

test('weighted by hand: (80x20 + 90x30 + 70x50) / 100 = (1600 + 2700 + 3500) / 100 = 78', () => {
  const r = run({});
  assert.equal(r.items[0].value, '78');
  assert.equal(r.items[2].value, '100');
  assert.equal(r.items[4].value, '80'); // simple average 240 / 3
  assert.deepEqual(r.table.rows[2], ['Final', '70', '50', '50.0%', '35']);
});

test('simple average ignores weights: (80 + 90 + 70) / 3 = 80', () => {
  const r = run({ kind: 'simple' });
  assert.equal(r.items[0].value, '80');
  assert.equal(r.items[2].value, '240');
  assert.equal(r.items[3].value, '70 and 90');
  assert.equal(spec.compute({ items: [{ value: '1' }, { value: '2' }], kind: 'simple', target: '' }).items[0].value, '1.5');
});

test('needed next value: weighted (80 x 125 - 7800) / 25 = 88; simple 85 x 4 - 240 = 100', () => {
  assert.equal(run({ target: '80', nextWeight: '25' }).items[5].value, '88');
  assert.equal(run({ kind: 'simple', target: '85' }).items[4].value, '100');
  assert.equal(needed({ total: 10, weight: 2 }, 5, 1), 5);
});

test('weights need not add to 100, and negative values are fine', () => {
  // credit hours: (3.0 x 3 + 4.0 x 1) / 4 = 3.25
  assert.ok(Math.abs(average([{ value: 3, weight: 3 }, { value: 4, weight: 1 }], true).avg - 3.25) < 1e-12);
  assert.equal(spec.compute({ items: [{ value: '-5' }, { value: '5' }, { value: '-3' }], kind: 'simple', target: '' }).items[0].value, '-1');
  assert.equal(run({ items: [{ value: '50', weight: '0' }, { value: '70', weight: '2' }] }).items[0].value, '70');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ items: [{ value: '50', weight: '0' }] }), /weights add up to 0/);
  assert.throws(() => run({ items: [{ value: 'eighty', weight: '1' }] }), /valid number for Row 1 value/);
  assert.throws(() => run({ items: [{ value: '80', weight: '-2' }] }), /at least 0/);
  assert.throws(() => run({ items: [{ value: '80', weight: '' }] }), /Enter a number for Row 1 weight/);
  assert.throws(() => run({ items: [] }), /at least one value/);
  assert.throws(() => run({ target: '80' }), /weight of the next item/);
  assert.throws(() => run({ items: [{ value: '1e5', weight: '1' }] }), /valid number/);
  assert.throws(() => run({ kind: 'median' }), /simple or weighted/);
});

test('grouped amounts: thousands and lakh commas are read whole, stray commas are refused', () => {
  // (1,25,000 + 75,000) / 2 = 1,00,000
  const r = spec.compute({ items: [{ value: '1,25,000' }, { value: '75,000' }], kind: 'simple', target: '' });
  assert.equal(r.items[0].value, '100,000');
  assert.equal(r.items[2].value, '200,000');
  assert.throws(() => spec.compute({ items: [{ value: '8,4' }], kind: 'simple', target: '' }), /Commas in Row 1 value may only group thousands/);
});
