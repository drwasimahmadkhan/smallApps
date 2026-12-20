const test = require('node:test');
const assert = require('node:assert/strict');
const { maxHR, zones, spec } = require('./logic.js');
test('tanaka', () => { assert.equal(maxHR(40), 180); });
test('zones', () => { assert.deepEqual(zones(200, null)[1].slice(1), [120, 140]); assert.deepEqual(zones(200, 60)[1].slice(1), [144, 158]); });
test('validation', () => { assert.throws(() => spec.compute({ age: '30', rest: '200', max: '' }), /between 30 and 120/); assert.equal(spec.compute({ age: '30', rest: '', max: '195' }).items[0].value, '195 bpm'); });
test('defaults: age 35 -> max 184 (208 - 24.5, rounded), zone 2 110-129', () => {
  const r = spec.compute({ age: '35', rest: '', max: '' });
  assert.equal(r.items[0].value, '184 bpm');
  assert.equal(r.items[3].value, '110–129 bpm'); // 60% and 70% of 184
  assert.deepEqual(r.table.rows[4].slice(1), [166, 184]);
});
test('Karvonen with resting pulse 60 and max 180: zone 3 = 60 + 120 x 70%..80% = 144-156', () => {
  assert.deepEqual(zones(180, 60)[2].slice(1), [144, 156]);
  assert.throws(() => spec.compute({ age: '30', rest: 'slow', max: '' }), /valid number/);
  assert.throws(() => spec.compute({ age: '30', rest: '', max: '300' }), /between 100 and 230/);
});
test('re-audit by hand: age 50, resting 70 -> max 208 - 35 = 173, reserve 103; zone 2 = 70 + 61.8..72.1 = 132-142, zone 4 = 152-163', () => {
  const r = spec.compute({ age: '50', rest: '70', max: '' });
  assert.equal(r.items[0].value, '173 bpm');
  assert.equal(r.items[1].value, 'Karvonen (uses resting pulse)');
  assert.equal(r.items[3].value, '132–142 bpm');
  assert.deepEqual(r.table.rows[3].slice(1), [152, 163]);
  assert.throws(() => spec.compute({ age: '30', rest: '110', max: '105' }), /lower than the maximum/);
  assert.throws(() => spec.compute({ age: '5', rest: '', max: '' }), /at least 10/);
});
