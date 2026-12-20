const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, readRecipes } = require('./logic.js');
const defaults = {};
spec.inputs.forEach(i => { defaults[i.id] = JSON.parse(JSON.stringify(i.value)); });
const run = o => spec.compute(Object.assign({}, defaults, o));
const amountOf = (r, name) => (r.table.rows.find(x => x[0] === name) || [])[1];

test('defaults by hand: karahi twice = 2 kg chicken; daal chawal twice = 500 g daal, 1 kg rice; paratha omelette for 4 from a 2-serving recipe doubles', () => {
  const r = run({});
  assert.deepEqual(r.items.map(i => i.value), ['7 (5 days)', '12', 'Nihari (add a recipe line to include it)', '5']);
  assert.equal(amountOf(r, 'chicken'), '2 kg');
  assert.equal(amountOf(r, 'rice'), '1 kg');
  assert.equal(amountOf(r, 'tomato'), '1.25 kg');           // 2 x 500 g + 250 g
  assert.equal(amountOf(r, 'eggs'), '12');                   // 4 (aloo anday) + 2 x 4 (omelette)
  assert.equal(amountOf(r, 'onion'), '3');                   // 2 (daal) + 1 (aloo)
  assert.equal(amountOf(r, 'ginger garlic paste'), '4 tbsp');
  assert.equal(amountOf(r, 'atta'), '400 g');
  assert.equal(amountOf(r, 'oil'), undefined);               // in the pantry
  assert.match(r.note, /Left off because you have them: oil, salt\./);
});

test('scaling for 6 people rounds whole items up and keeps weights exact', () => {
  const r = run({ people: '6', plan: [{ day: 'Monday', meal: 'Dinner', dish: 'daal CHAWAL' }] });
  assert.equal(amountOf(r, 'onion'), '2');      // 1 x 6/4 = 1.5 onions -> 2
  assert.equal(amountOf(r, 'masoor daal'), '375 g');
  assert.equal(amountOf(r, 'rice'), '750 g');
  assert.equal(amountOf(r, 'haldi'), '1.5 tsp');
  assert.match(r.text, /Monday\n  Dinner: daal CHAWAL\n\nGrocery list\n- 375 g masoor daal/);
});

test('recipes: servings optional, units merge (500 g + 1 kg, 1 tbsp + 3 tsp), ingredients with no amount are "as needed"', () => {
  const rec = readRecipes('Chai: 1/2 l milk, 2 tsp patti, sugar\nHalwa (serves 2): 1 kg suji');
  assert.equal(rec.get('chai').serves, 1);
  assert.equal(rec.get('chai').ingredients[0].qty, 500);
  assert.equal(rec.get('chai').ingredients[2].qty, null);
  const r = run({ people: '1', pantry: '', recipes: 'A: 500 g rice, 1 tbsp ghee, salt\nB: 1 kg rice, 3 tsp ghee, salt',
    plan: [{ day: 'Monday', meal: 'Lunch', dish: 'A' }, { day: 'Sunday', meal: 'Lunch', dish: 'B' }] });
  assert.deepEqual(r.table.rows, [['rice', '1.5 kg', 'A, B'], ['ghee', '2 tbsp', 'A, B'], ['salt', 'as needed', 'A, B']]);
});

test('refuses unreadable recipes, plans and household sizes with a clear message', () => {
  assert.throws(() => run({ recipes: 'Karahi 1 kg chicken' }), /write it as Dish \(serves 4\)/);
  assert.throws(() => run({ recipes: 'Karahi (serves four): 1 kg chicken' }), /valid number for Recipe line 1 servings/);
  assert.throws(() => run({ recipes: 'Karahi: 0 kg chicken' }), /more than 0/);
  assert.throws(() => run({ recipes: 'A: rice\na: rice' }), /already has a recipe/);
  assert.throws(() => run({ people: '0' }), /at least 1/);
  assert.throws(() => run({ plan: [{ day: 'Funday', meal: 'Lunch', dish: 'X' }] }), /choose a day/);
  assert.throws(() => run({ plan: [{ day: 'Monday', meal: 'Lunch', dish: ' ' }] }), /at least one meal/);
});
