const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, mifflin, katch, heightCm } = require('./logic.js');
const run = o => spec.compute(Object.assign({ sex: 'male', age: '30', weight: '70', height: '175', activity: 'moderate', bodyfat: '' }, o));

test('man 30, 70 kg, 175 cm: BMR 700 + 1093.75 − 150 + 5 = 1,648.75; x 1.55 = 2,555.6', () => {
  assert.equal(mifflin('male', 70, 175, 30), 1648.75);
  const r = run({});
  assert.equal(r.items[0].value, '2,556 kcal a day');
  assert.equal(r.items[1].value, '1,649 kcal (Mifflin-St Jeor)');
  assert.equal(r.items[2].value, '2,006 kcal'); // 2,555.6 − 3,850 / 7 = 2,005.6
  assert.equal(r.items[3].value, '2,831 kcal'); // + 275
});
test('woman 25, 60 kg, 165 cm, desk job: 1,345.25 x 1.2 = 1,614; losing 1 kg a week is flagged', () => {
  assert.equal(mifflin('female', 60, 165, 25), 1345.25);
  const r = run({ sex: 'female', age: '25', weight: '60', height: '165', activity: 'sedentary' });
  assert.equal(r.items[0].value, '1,614 kcal a day');
  assert.deepEqual(r.table.rows[0], ['Lose 1 kg a week', '514 kcal', '−1,100', 'Below the usual safe minimum of 1,200']);
  assert.equal(r.table.rows[3][3], 'OK');
});
test('body fat 20%: Katch-McArdle 370 + 21.6 x 56 = 1,579.6', () => {
  assert.ok(Math.abs(katch(70, 20) - 1579.6) < 1e-9);
  const r = run({ bodyfat: '20' });
  assert.equal(r.items[1].value, '1,580 kcal (Katch-McArdle)');
  assert.equal(r.items[4].value, '1,649 kcal');
});
test('height in feet and inches: 5\'9" = 69 in = 175.26 cm; 6 ft = 182.88 cm', () => {
  assert.ok(Math.abs(heightCm('5\'9"') - 175.26) < 1e-9);
  assert.ok(Math.abs(heightCm('5 ft 9 in') - 175.26) < 1e-9);
  assert.ok(Math.abs(heightCm('6 ft') - 182.88) < 1e-9);
  assert.equal(run({ height: '5\'9' }).items[4].value, '175.3 cm');
});
test('refuses children, impossible weights and heights, text and bad options', () => {
  assert.throws(() => run({ age: '12' }), /at least 18/);
  assert.throws(() => run({ weight: '0' }), /at least 30/);
  assert.throws(() => run({ weight: 'seventy' }), /valid number/);
  assert.throws(() => run({ height: '17' }), /at least 100/);
  assert.throws(() => run({ height: '5\'13' }), /at most 11.99/);
  assert.throws(() => run({ bodyfat: '80' }), /at most 60/);
  assert.throws(() => run({ activity: 'couch' }), /Choose a valid activity level/);
  assert.throws(() => run({ sex: 'x' }), /Choose a valid sex/);
});
