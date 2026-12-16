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

test('re-audit: category matches the BMI shown, imperial height limits and plain numbers only', () => {
  // 72.13 kg at 1.70 m: 72.13 / 2.89 = 24.958, shown as 25.0, so it must read Overweight (WHO 25 to 29.9), not Healthy
  const r = spec.compute({ units: 'metric', weight: '72.13', height: '170', inches: '0', asian: false });
  assert.equal(r.items[0].value, '25.0');
  assert.equal(r.items[1].value, 'Overweight');
  // 0 ft 11 in is far too short to be an adult height
  assert.throws(() => spec.compute({ units: 'imperial', weight: '150', height: '0', inches: '11', asian: false }), /between 1 ft 8 in and 8 ft 11 in/);
  // 5 ft 9 in = 69 in = 1.7526 m; 154 lb = 69.853 kg; BMI 22.7
  assert.equal(spec.compute({ units: 'imperial', weight: '154', height: '5', inches: '9', asian: false }).items[0].value, '22.7');
  assert.throws(() => spec.compute({ units: 'metric', weight: '0x48', height: '172', asian: true }), /valid number for Weight/);
  assert.throws(() => spec.compute({ units: 'metric', weight: '72', height: '1.72e2', asian: true }), /valid number for Height/);
});
