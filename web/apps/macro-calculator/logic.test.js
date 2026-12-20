const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { sex: 'male', age: '30', weight: '70', height: '175', activity: 'moderate', goal: 'keep', calories: '', protein: '1.6', fat: '25', meals: '3' };
const run = o => app.spec.compute(Object.assign({}, base, o));

test('man, 30, 70 kg, 175 cm, moderate: BMR 1,648.75 and 2,556 kcal by hand', () => {
  // 10*70 + 6.25*175 - 5*30 + 5 = 700 + 1093.75 - 150 + 5 = 1648.75; x1.55 = 2555.56 -> 2556
  assert.equal(app.bmr('male', 70, 175, 30), 1648.75);
  const r = run({});
  assert.equal(r.items[0].value, '2,556 kcal');
  // protein 1.6 x 70 = 112 g = 448 kcal; fat 25% = 639 kcal = 71 g; carbs (2556-448-639)/4 = 367.25 g
  assert.equal(r.items[1].value, '112 g (448 kcal, 18%)');
  assert.equal(r.items[3].value, '71 g (639 kcal, 25%)');
  assert.equal(r.items[2].value, '367 g (1,469 kcal, 57%)');
  assert.deepEqual(r.table.rows[0], ['Protein', '112 g', '37 g']);
});
test('woman uses -161 and a weight-loss goal takes 500 kcal off', () => {
  // 10*60 + 6.25*160 - 5*40 - 161 = 600 + 1000 - 200 - 161 = 1239; sedentary 1486.8 - 500 = 986.8 -> 987
  const r = run({ sex: 'female', age: '40', weight: '60', height: '160', activity: 'sedentary', goal: 'lose' });
  assert.equal(r.items[0].value, '987 kcal');
  assert.match(r.note, /below the 1200 kcal/);
});
test('own calorie target overrides the formula', () => {
  const r = run({ calories: '2,000', protein: '2', fat: '30' });
  // protein 140 g = 560 kcal; fat 600 kcal = 66.7 g; carbs 840 kcal = 210 g
  assert.equal(r.items[0].value, '2,000 kcal (your target)');
  assert.equal(r.items[2].value, '210 g (840 kcal, 42%)');
  assert.equal(r.items[3].value, '67 g (600 kcal, 30%)');
});
test('refuses bad and impossible input with friendly messages', () => {
  assert.throws(() => run({ weight: 'seventy' }), /valid number for Weight/);
  assert.throws(() => run({ calories: '2k' }), /valid number for Own calorie target/);
  assert.throws(() => run({ activity: 'toString' }), /Choose a valid activity level/);
  assert.throws(() => run({ calories: '1000', protein: '3', weight: '120', height: '190' }), /already go over 1000 kcal/);
  assert.throws(() => run({ age: '-5' }), /at least 15/);
});
