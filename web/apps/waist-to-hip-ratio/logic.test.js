const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, whrRisk, waistRisk, whtrRisk } = require('./logic.js');
const run = o => spec.compute(Object.assign({ sex: 'male', unit: 'cm', waist: '94', hip: '100', height: '172', asian: true }, o));

test('man 94 / 100 cm: ratio 0.94 is at or above 0.90, so substantially increased risk', () => {
  const r = run({});
  assert.equal(r.items[0].value, '0.94');
  assert.equal(r.items[1].value, 'Substantially increased risk (WHO cut-off 0.90)');
  assert.equal(r.items[2].value, 'Apple (fat around the middle)');
  assert.equal(r.items[3].value, 'Increased risk (from 90 cm)');
  assert.equal(r.items[4].value, '0.55: Increased risk'); // 94 / 172 = 0.5465
  assert.equal(r.items[6].value, 'under 90.0 cm'); // 0.90 x 100
});
test('woman 78 / 100 cm, 165 cm: ratio 0.78 below 0.85, waist below 80, ratio to height 0.47', () => {
  const r = run({ sex: 'female', waist: '78', hip: '100', height: '165' });
  assert.equal(r.items[1].value, 'Low risk (WHO cut-off 0.85)');
  assert.equal(r.items[3].value, 'Low risk (from 80 cm)');
  assert.equal(r.items[4].value, '0.47: Healthy');
  assert.equal(r.items.length, 6);
});
test('cut-off edges: exactly 0.90 and 0.85 count as increased; waist cut-offs South Asian vs general', () => {
  assert.equal(whrRisk('male', 0.9), 'Substantially increased risk');
  assert.equal(whrRisk('male', 0.89), 'Low risk');
  assert.equal(whrRisk('female', 0.85), 'Substantially increased risk');
  assert.equal(waistRisk('male', 92, 'asian'), 'Increased risk');
  assert.equal(waistRisk('male', 92, 'general'), 'Low risk');
  assert.equal(waistRisk('male', 102, 'general'), 'Substantially increased risk');
  assert.equal(whtrRisk(0.6), 'High risk');
});
test('inches: 37 / 39.4 in = 0.94 and the same risk; no height means no height lines', () => {
  const r = run({ unit: 'in', waist: '37', hip: '39.4', height: '' });
  assert.equal(r.items[0].value, '0.94');
  assert.equal(r.items[3].value, 'Increased risk (from 35.4 in)'); // 37 in = 94 cm, cut-off 90 cm = 35.4 in
  assert.ok(!r.items.some(i => /height/.test(i.label)));
});
test('refuses swapped or impossible sizes, text and bad options', () => {
  assert.throws(() => run({ waist: '190', hip: '60' }), /outside the human range/);
  assert.throws(() => run({ waist: '0' }), /at least 40/);
  assert.throws(() => run({ hip: 'big' }), /valid number/);
  assert.throws(() => run({ height: '17' }), /at least 100/);
  assert.throws(() => run({ unit: 'ft' }), /Choose a valid unit/);
});
test('a ratio just under the cut-off is not shown as the cut-off: 89.6 / 100 = 0.896 shows 0.896, low risk', () => {
  const r = run({ waist: '89.6', hip: '100' });
  assert.equal(r.items[0].value, '0.896');
  assert.equal(r.items[1].value, 'Low risk (WHO cut-off 0.90)');
  assert.equal(run({ waist: '91', hip: '100' }).items[0].value, '0.91');
});
