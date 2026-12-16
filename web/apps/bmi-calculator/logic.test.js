const test = require('node:test');
const assert = require('node:assert/strict');
const { bmi, category, spec } = require('./logic.js');
test('bmi value', () => { assert.ok(Math.abs(bmi(70, 1.75) - 22.857) < 0.001); });
test('categories', () => { assert.equal(category(24, false), 'Healthy'); assert.equal(category(24, true), 'Overweight'); assert.equal(category(17, true), 'Underweight'); });
test('imperial equals metric', () => {
  const a = spec.compute({ units: 'imperial', weight: '154.32', height: '5', inches: '9', asian: false });
  const b = spec.compute({ units: 'metric', weight: '70', height: '175.26', inches: '0', asian: false });
  assert.equal(a.items[0].value, b.items[0].value);
});
test('bad height', () => { assert.throws(() => spec.compute({ units: 'metric', weight: '70', height: '10', asian: true }), /Height/); });
test('defaults by hand: 72 kg, 1.72 m -> BMI 24.3, overweight on Asian cut-offs, lose 4.0 kg to reach 68.0', () => {
  const r = spec.compute({ units: 'metric', weight: '72', height: '172', inches: '0', asian: true });
  assert.equal(r.items[0].value, '24.3'); // 72 / 2.9584
  assert.equal(r.items[1].value, 'Overweight');
  assert.equal(r.items[2].value, '54.7 – 68.0 kg'); // 18.5 and 23 x 2.9584
  assert.equal(r.items[3].value, 'lose 4.0 kg');
  assert.equal(spec.compute({ units: 'metric', weight: '72', height: '172', asian: false }).items[3].value, 'you are in the healthy range');
});
test('rejects zero weight and unknown units', () => {
  assert.throws(() => spec.compute({ units: 'metric', weight: '0', height: '170', asian: true }), /greater than 0/);
  assert.throws(() => spec.compute({ units: 'stone', weight: '70', height: '170', asian: true }), /units/);
});
