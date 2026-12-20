const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const text = '1 1/2 kg chicken\n250 g yoghurt\n2 cups rice\n½ tsp salt\n3 eggs\n2-3 green chillies\n⅓ cup oil\nSalt to taste';
const run = o => app.spec.compute(Object.assign({ from: '4', to: '6', mode: 'fraction', text }, o));

test('4 to 6 servings (x1.5) worked by hand', () => {
  const r = run({});
  assert.equal(r.text, '2.25 kg chicken\n375 g yoghurt\n3 cups rice\n3/4 tsp salt\n4 1/2 eggs\n3-4 1/2 green chillies\n1/2 cup oil\nSalt to taste');
  assert.equal(r.items[0].value, '× 1.5 (4 → 6 servings)');
  assert.equal(r.items[1].value, '7');
  assert.equal(r.items[2].value, '1');
});
test('halving and odd factors give the nearest kitchen fraction', () => {
  const r = run({ to: '2' });
  assert.equal(r.text.split('\n')[0], '0.75 kg chicken');
  assert.equal(r.text.split('\n')[4], '1 1/2 eggs');
  // 1/3 / 2 = 1/6: the nearest kitchen fraction (1/8) is 25% off, so the decimal is shown
  assert.equal(r.text.split('\n')[6], '0.17 cup oil');
  assert.equal(app.fraction(2 / 3), '2/3');
  assert.equal(app.fraction(0.99), '1');
  assert.equal(app.fraction(1.3333333), '1 1/3');
  assert.equal(app.fraction(0.375), '3/8');
});
test('decimals mode, bullets, mixed unicode and "to" ranges', () => {
  assert.equal(app.scaleLine('- 1½ cups milk', 2, 'fraction', 1).text, '- 3 cups milk');
  assert.equal(app.scaleLine('2 to 3 tbsp ghee', 2, 'fraction', 1).text, '4 to 6 tbsp ghee');
  assert.equal(app.scaleLine('1/4 cup sugar', 3, 'decimal', 1).text, '0.75 cup sugar');
  assert.equal(app.scaleLine('1,000 ml water', 0.5, 'fraction', 1).text, '500 ml water');
  assert.equal(app.scaleLine('Chicken (washed)', 2, 'fraction', 1).text, 'Chicken (washed)');
  assert.equal(app.scaleLine('2nd layer: cream', 2, 'fraction', 1).text, '2nd layer: cream');
  assert.equal(app.scaleLine('500g mince', 1.5, 'fraction', 1).text, '750g mince');
  assert.equal(app.scaleLine('1 (400 g) tin tomatoes', 2, 'fraction', 1).text, '2 (400 g) tin tomatoes');
});
test('refuses bad servings, empty lists and zero denominators', () => {
  assert.throws(() => run({ from: 'four' }), /valid number for Recipe serves/);
  assert.throws(() => run({ to: '0' }), /greater than 0/);
  assert.throws(() => run({ text: '  \n ' }), /Paste the ingredient list/);
  assert.throws(() => run({ text: '1/0 cup sugar' }), /Line 1: 1\/0 is not a quantity/);
  assert.throws(() => run({ mode: 'roman' }), /Choose a valid display/);
});
