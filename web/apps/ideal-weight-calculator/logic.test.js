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
test('feet and inches end to end: 5 ft 2 in = 157.48 cm, standard range 45.9-61.8 kg, Devine female 50.1 kg', () => {
  const { spec } = require('./logic.js');
  const r = spec.compute({ unit: 'ftin', cm: '', feet: '5', inches: '2', sex: 'female', asian: false });
  assert.equal(r.items[3].value, '157.5 cm'); // 62 in x 2.54
  assert.equal(r.items[0].value, '45.9 – 61.8 kg'); // 18.5 and 24.9 x 1.5748²
  assert.deepEqual(r.table.rows[0], ['Devine', '50.1']); // 45.5 + 2.3 x 2
  assert.deepEqual(r.table.rows[3], ['Hamwi', '49.9']); // 45.5 + 2.2 x 2
});
test('refuses unclear feet, too tall heights and unknown units', () => {
  assert.throws(() => heightCm({ unit: 'ftin', feet: '5.5', inches: '3' }), /whole feet/);
  assert.ok(Math.abs(heightCm({ unit: 'ftin', feet: '5.5', inches: '' }) - 167.64) < 1e-9); // 66 in x 2.54
  assert.throws(() => heightCm({ unit: 'ftin', feet: '8', inches: '6' }), /at most 250 cm/);
  assert.throws(() => heightCm({ unit: 'metres', cm: '1.7' }), /Choose a valid height unit/);
});
