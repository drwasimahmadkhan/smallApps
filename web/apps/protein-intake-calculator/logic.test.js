const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, protein } = require('./logic.js');
const run = o => spec.compute(Object.assign({ weight: '70', goal: 'muscle', goalWeight: '', meals: '3', calories: '' }, o));

test('70 kg building muscle: 1.6 to 2.2 g/kg = 112 to 154 g, aim for the middle 133 g', () => {
  const r = run({});
  assert.equal(r.items[0].value, '133 g');
  assert.equal(r.items[1].value, '112 g to 154 g (1.6 to 2.2 g per kg)');
  assert.equal(r.items[2].value, '44 g'); // 133 / 3 = 44.3
  assert.equal(r.items[3].value, '532 kcal (4 kcal per gram)');
  assert.equal(r.items[4].value, '70 kg (your weight)');
});
test('sedentary 60 kg: 0.8 to 1.0 g/kg = 48 to 60 g, target 54 g; one egg (6 g) is 3 eggs for an 18 g meal', () => {
  const r = run({ weight: '60', goal: 'sedentary' });
  assert.equal(r.items[0].value, '54 g');
  assert.equal(r.items[2].value, '18 g');
  assert.deepEqual(r.table.rows[0], ['Egg, 1 large', '6 g', '3.0']);
  assert.deepEqual(protein(60, 'sedentary'), { low: 48, high: 60, target: 54 });
});
test('a goal weight is used instead: 110 kg, goal 80 kg, losing fat = 128 to 192 g, target 160 g, and a calorie share', () => {
  const r = run({ weight: '110', goalWeight: '80', goal: 'fatloss', meals: '4', calories: '2000' });
  assert.equal(r.items[0].value, '160 g');
  assert.equal(r.items[1].value, '128 g to 192 g (1.6 to 2.4 g per kg)');
  assert.equal(r.items[2].value, '40 g');
  assert.equal(r.items[4].value, '80 kg (your goal weight)');
  assert.equal(r.items[5].value, '32.0%: within the usual 10 to 35%'); // 160 x 4 / 2000
});
test('fixed RDA goals show one figure; a heavy weight without a goal weight gets a hint; too much protein for the calories is flagged', () => {
  const r = run({ goal: 'pregnant', weight: '65' });
  assert.equal(r.items[0].value, '72 g'); // 65 x 1.1 = 71.5
  assert.equal(r.items[1].value, '72 g (1.1 g per kg)');
  assert.match(run({ weight: '120' }).note, /enter a goal weight/);
  assert.match(run({ calories: '1200' }).items[5].value, /44\.3%: above the usual 35%/); // 133 x 4 / 1200
});
test('refuses missing or odd weights, fractional meals, odd calories and unknown goals', () => {
  assert.throws(() => run({ weight: '' }), /valid number for Weight/);
  assert.throws(() => run({ weight: '10' }), /at least 30/);
  assert.throws(() => run({ goalWeight: 'slim' }), /valid number for Goal weight/);
  assert.throws(() => run({ meals: '2.5' }), /whole number/);
  assert.throws(() => run({ meals: '0' }), /at least 1/);
  assert.throws(() => run({ calories: '100' }), /at least 800/);
  assert.throws(() => run({ goal: 'bulk' }), /Choose a valid goal/);
});
