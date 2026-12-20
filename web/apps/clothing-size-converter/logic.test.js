const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, lookup, fromMeasure } = require('./logic.js');
const run = (v) => spec.compute(Object.assign({ cat: 'women', from: 'UK', size: '12', measure: '' }, v));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('women UK 12 = US 8, EU 38, France 40, Italy 44, Japan 13, M (UK = US + 4, DE = UK + 26, FR = UK + 28, IT = UK + 32)', () => {
  const r = run({});
  assert.equal(item(r, 'US'), '8');
  assert.equal(item(r, 'EU (Germany and most of Europe)'), '38');
  assert.equal(item(r, 'France, Spain, Belgium'), '40');
  assert.equal(item(r, 'Italy'), '44');
  assert.equal(item(r, 'Australia / NZ'), '12');
  assert.equal(item(r, 'Japan'), '13');
  assert.equal(item(r, 'Letter (XS to XXL)'), 'M');
  assert.equal(r.table.rows.filter(x => x[8] === '◀ yours').length, 1);
});

test('a letter size covers several number sizes', () => {
  const r = run({ from: 'INT', size: 'm' });
  assert.equal(item(r, 'UK'), '12 to 14');
  assert.equal(item(r, 'US'), '8 to 10');
  assert.match(r.note, /covers 2 number sizes/);
  assert.equal(lookup('suits', 'INT', '2xl').length, 1); // 2XL read as XXL
});

test('men: collar 15.5 in = EU 39 cm, chest 40 = EU 50, waist 32 = EU 48', () => {
  const shirt = run({ cat: 'shirts', from: 'US', size: '15½' });
  assert.equal(item(shirt, 'EU (Germany and most of Europe)'), '39');
  assert.equal(item(shirt, 'Letter (XS to XXL)'), 'M');
  assert.equal(item(run({ cat: 'suits', from: 'UK', size: '40' }), 'Italy'), '50');
  assert.equal(item(run({ cat: 'trousers', from: 'EU', size: '48' }), 'US / UK'), '32');
});

test('men: size from a tape measurement rounds up to the next size', () => {
  // neck 39 cm / 2.54 = 15.35 in -> collar 15.5; chest 100 cm = 39.37 in -> 40; waist 81 cm = 31.89 in -> 32
  assert.equal(fromMeasure('shirts', 39).row.US, 15.5);
  assert.equal(fromMeasure('suits', 100).row.US, 40);
  assert.equal(fromMeasure('trousers', 81).row.US, 32);
  assert.equal(fromMeasure('shirts', 35.56).row.US, 14); // exactly 14 in stays 14
  const r = run({ cat: 'shirts', measure: '39' });
  assert.equal(r.items[0].value, '39.0 cm = 15.35 in, so size 15.5 (the next size up)');
  assert.equal(item(r, 'EU (Germany and most of Europe)'), '39');
});

test('refuses sizes not in the chart, wrong systems and bad measurements with a clear message', () => {
  assert.throws(() => run({ size: '13' }), /13 is not a UK size.*Sizes: 4, 6, 8/);
  assert.throws(() => run({ cat: 'shirts', from: 'JP', size: '15' }), /have no Japan sizes/);
  assert.throws(() => run({ size: '' }), /Enter a size/);
  assert.throws(() => run({ size: '1x2' }), /valid number/);
  assert.throws(() => run({ measure: '90' }), /only for men's/);
  assert.throws(() => run({ cat: 'shirts', measure: 'abc' }), /valid number/);
  assert.throws(() => run({ cat: 'shirts', measure: '60' }), /outside this chart/);
  assert.throws(() => run({ cat: 'toString' }), /Choose a valid clothing type/);
});
