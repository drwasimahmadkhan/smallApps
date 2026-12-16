const test = require('node:test');
const assert = require('node:assert/strict');
const { epley, brzycki, roundTo, spec } = require('./logic.js');

test('Epley and Brzycki formulas', () => {
  assert.ok(Math.abs(epley(100, 10) - 133.333) < 1e-3); // 100 x (1 + 10/30)
  assert.ok(Math.abs(brzycki(100, 10) - 133.333) < 1e-3); // 100 x 36 / 27
  assert.equal(brzycki(100, 1), 100); assert.equal(epley(100, 1), 100);
});
test('rounding to plate steps', () => { assert.equal(roundTo(91.3, 2.5), 92.5); assert.equal(roundTo(91.2, 2.5), 90); });
test('defaults by hand: 80 kg x 5 -> Epley 93.3, Brzycki 90, average 91.7 -> 92.5 kg', () => {
  const r = spec.compute({ w: '80', r: '5', unit: 'kg', step: '2.5' });
  assert.equal(r.items[0].value, '92.5 kg');
  assert.equal(r.items[1].value, '93.3 kg'); assert.equal(r.items[2].value, '90.0 kg');
  assert.equal(r.items[3].value, '202.1 lb');
  assert.deepEqual(r.table.rows[3], ['80%', '72.5 kg', '8']); // 73.3 rounds to 72.5; 37 - 28.8 = 8.2 reps
});
test('rejects too many reps, bad weight and unit', () => {
  assert.throws(() => spec.compute({ w: '50', r: '20', unit: 'kg', step: '2.5' }), /at most 12/);
  assert.throws(() => spec.compute({ w: 'heavy', r: '5', unit: 'kg', step: '2.5' }), /valid number/);
  assert.throws(() => spec.compute({ w: '50', r: '5', unit: 'stone', step: '2.5' }), /kg or lb/);
});
