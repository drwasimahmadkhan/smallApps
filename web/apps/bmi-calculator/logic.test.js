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
