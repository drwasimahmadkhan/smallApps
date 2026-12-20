const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, convert, parseAmount, kitchen } = require('./logic.js');
const run = o => spec.compute(Object.assign({ amount: '2', from: 'cup', ingredient: 'flour', system: 'us' }, o));

test('2 US cups of plain flour = 2 x 120 g = 240 g = 32 tbsp = 96 tsp', () => {
  const r = run({});
  assert.equal(r.items[0].value, '240 g');
  assert.equal(r.items[2].value, '32');
  assert.equal(r.items[3].value, '96');
  assert.equal(r.items[4].value, '473 ml'); // 2 x 236.6
});

test('100 g white sugar = half a US cup (200 g per cup) = 8 tablespoons', () => {
  const r = run({ amount: '100', from: 'g', ingredient: 'sugar' });
  assert.equal(r.items[1].value, '0.5 (about ½)');
  assert.equal(r.items[2].value, '8');
});

test('1 tbsp butter = 227 / 16 = 14.2 g; metric cup of flour = 250 x 120 / 236.6 = 126.8 g', () => {
  assert.ok(Math.abs(convert(1, 'tbsp', 'butter', 'us').g - 14.1875) < 1e-9);
  assert.ok(Math.abs(convert(1, 'cup', 'flour', 'metric').g - 126.8) < 0.05);
  assert.ok(Math.abs(convert(1, 'lb', 'water', 'us').ml - 453.59) < 0.01);
});

test('amounts typed as fractions: 1 1/2, 3/4, 1½ and 2 ¾', () => {
  assert.equal(parseAmount('1 1/2'), 1.5);
  assert.equal(parseAmount('3/4'), 0.75);
  assert.equal(parseAmount('1½'), 1.5);
  assert.equal(parseAmount('2 ¾'), 2.75);
  assert.equal(kitchen(1.5), '1 ½');
  assert.equal(kitchen(0.3333), '⅓'); // thirds are common cup marks
  assert.equal(kitchen(0.45), ''); // between ⅜ and ½, not close to either
  assert.equal(run({ amount: '1 1/2' }).items[0].value, '180 g');
});

test('75 g of atta at 113 g per cup = 0.664 cup, shown as about ⅔ cup; ghee uses 205 g per cup', () => {
  const r = run({ amount: '75', from: 'g', ingredient: 'atta' });
  assert.equal(r.items[1].value, '0.66 (about ⅔)');
  assert.equal(convert(1, 'cup', 'ghee', 'us').g, 205); // USDA butter oil, 205 g per cup
});

test('refuses blank, zero, words, x/0, unknown ingredients and huge amounts', () => {
  assert.throws(() => run({ amount: '' }), /valid number/);
  assert.throws(() => run({ amount: '0' }), /greater than 0/);
  assert.throws(() => run({ amount: 'two' }), /valid number/);
  assert.throws(() => run({ amount: '1/0' }), /0 at the bottom/);
  assert.throws(() => run({ ingredient: 'constructor' }), /valid ingredient/);
  assert.throws(() => run({ amount: '5000', from: 'kg' }), /1,000 kg/);
});
