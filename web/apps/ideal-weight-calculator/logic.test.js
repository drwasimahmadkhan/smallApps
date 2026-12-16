const test = require('node:test');
const assert = require('node:assert/strict');
const { range, heightCm, formulas } = require('./logic.js');
test('range at 170 cm', () => { const [lo, hi] = range(170, false); assert.ok(Math.abs(lo - 53.465) < 1e-3 && Math.abs(hi - 71.961) < 1e-3); assert.ok(range(170, true)[1] < hi); });
test('feet inches', () => { assert.ok(Math.abs(heightCm({ unit: 'ftin', feet: '5', inches: '7' }) - 170.18) < 1e-9); assert.throws(() => heightCm({ unit: 'ftin', feet: '5', inches: '12' })); });
test('devine', () => { assert.ok(Math.abs(formulas(152.4, 'male').Devine - 50) < 1e-9); });
test('defaults by hand: 170 cm Asian range 53.5-66.2 kg (118-146 lb), Devine male 65.9 kg', () => {
  const { spec } = require('./logic.js');
  const r = spec.compute({ unit: 'cm', cm: '170', feet: '', inches: '', sex: 'male', asian: true });
  assert.equal(r.items[0].value, '53.5 – 66.2 kg'); // 18.5 and 22.9 x 1.7²
  assert.equal(r.items[1].value, '118 – 146 lb');
  assert.deepEqual(r.table.rows[0], ['Devine', '65.9']); // 50 + 2.3 x (66.93 in - 60)
  assert.equal(formulas(170, 'female').Robinson.toFixed(1), '60.8'); // 49 + 1.7 x 6.93
});
test('rejects bad heights and inches', () => {
  const { spec } = require('./logic.js');
  assert.throws(() => heightCm({ unit: 'ftin', feet: '5', inches: 'x' }), /valid number/);
  assert.throws(() => spec.compute({ unit: 'cm', cm: '20', sex: 'male' }), /at least 60/);
  assert.throws(() => spec.compute({ unit: 'cm', cm: '170', sex: 'x' }), /male or female/);
});
