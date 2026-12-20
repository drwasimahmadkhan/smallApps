const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const recipes = app.spec.inputs[0].value;
const run = o => app.spec.compute(Object.assign({ recipes, search: '', have: '', open: '', servings: '' }, o));

test('lists every recipe by name and shows the first in full', () => {
  const r = run({});
  assert.equal(r.items[0].value, '3');
  assert.deepEqual(r.table.rows.map(x => x[0]), ['Aloo Paratha', 'Chicken Karahi', 'Masoor Daal']);
  assert.equal(r.items[2].value, 'Aloo Paratha');
  assert.match(r.text, /^ALOO PARATHA\nServes 2 · 40 min\n\nIngredients:\n- 2 cups flour/);
  assert.match(r.text, /Method:\n1\. Boil and mash/);
});

test('scales Chicken Karahi from 4 to 6 servings (x1.5, worked by hand)', () => {
  const r = run({ open: 'karahi', servings: '6' });
  assert.match(r.text, /Serves 6 \(scaled from 4\)/);
  assert.match(r.text, /- 1 1\/2 kg chicken\n- 6 tomatoes\n- 3\/4 cup oil\n- 2 1\/4 tsp salt/);
  const half = run({ open: 'Masoor Daal', servings: '2' });
  assert.match(half.text, /- 1\/2 cup red lentils\n- 1 1\/2 cups water/);
  assert.match(half.text, /- 1\/4 tsp turmeric/);
});

test('amounts: ranges, unicode halves and plain text lines', () => {
  assert.equal(app.scaleLine('2-3 cloves garlic', 2), '4-6 cloves garlic');
  assert.equal(app.scaleLine('½ cup milk', 2), '1 cup milk');
  assert.equal(app.scaleLine('1½ cups rice', 2), '3 cups rice');
  assert.equal(app.scaleLine('Salt to taste', 3), 'Salt to taste');
  assert.equal(app.niceAmount(2.4), '2.4');
  assert.equal(app.itemName('2 cloves of garlic'), 'garlic');
  assert.equal(app.niceAmount(1 / 3), '1/3');
});

test('search and "what can I cook" with what is in the kitchen', () => {
  const veg = run({ search: 'vegetarian' });
  assert.equal(veg.items[1].value, '2');
  assert.deepEqual(veg.table.rows.map(x => x[0]), ['Aloo Paratha', 'Masoor Daal']);
  const k = run({ have: 'lentils, water, onion, salt, turmeric' });
  assert.equal(k.items[3].value, 'Masoor Daal');
  assert.deepEqual(k.table.rows[0].slice(4), ['5 of 5', 'Nothing']);
  assert.deepEqual(k.table.rows.find(x => x[0] === 'Aloo Paratha').slice(4), ['1 of 4', 'flour, potatoes, ghee']);
  assert.equal(run({ search: 'pizza' }).items[2].value, '—');
});

test('refuses unclear recipe text, unknown names and bad servings', () => {
  assert.throws(() => run({ recipes: 'Just some text' }), /start each recipe with a heading/);
  assert.throws(() => run({ recipes: '# A\n- 1 egg\n# a\n- 2 eggs' }), /Two recipes are called "a"/);
  assert.throws(() => run({ recipes: '# A\nServes: many' }), /valid number for Serves in "A"/);
  assert.throws(() => run({ open: 'Biryani' }), /No recipe is called "Biryani"/);
  assert.throws(() => run({ servings: '0' }), /at least 1/);
  assert.throws(() => run({ recipes: '# Tea\n- 1 cup water', servings: '2' }), /no "Serves:" line/);
  assert.throws(() => run({ recipes: '' }), /at least one recipe/);
});
