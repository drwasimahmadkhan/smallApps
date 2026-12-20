const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, walk, PACES } = require('./logic.js');
const run = o => spec.compute(Object.assign({ steps: '10000', height: '170', step: '', weight: '70', pace: 'normal' }, o));

test('10,000 steps at 170 cm: step 0.414 x 170 = 70.38 cm, so 7.038 km = 4.37 miles', () => {
  const r = run({});
  assert.equal(r.items[0].value, '7.04 km');
  assert.equal(r.items[1].value, '4.37 miles'); // 7.038 / 1.609344 = 4.373
  assert.equal(r.items[4].value, '70.4 cm, estimated as 0.414 × 170 cm');
  assert.equal(r.items[5].value, '1,421'); // 100,000 / 70.38 = 1,420.9
});
test('time and calories at 4.8 km/h: 7.038 / 4.8 = 1.466 h = 1 h 28 min; 245 x 1.46625 = 359.2 kcal, 257 above rest', () => {
  const r = run({});
  assert.equal(r.items[2].value, '1 h 28 min');
  assert.equal(r.items[3].value, '359 kcal (257 above what you burn at rest)');
  const w = walk(10000, 70.38, 70, PACES.normal);
  assert.ok(Math.abs(w.kcal - 359.231) < 0.001);
});
test('a measured step of 75 cm wins over height: 8,000 steps = 6 km; brisk 5.6 km/h is 1 h 4 min', () => {
  const r = run({ steps: '8,000', step: '75', height: '', pace: 'brisk', weight: '80' });
  assert.equal(r.items[0].value, '6.00 km');
  assert.equal(r.items[2].value, '1 h 4 min'); // 6 / 5.6 = 1.0714 h = 64.3 min
  assert.equal(r.items[3].value, '369 kcal (283 above what you burn at rest)'); // 4.3 x 80 x 1.0714 = 368.6; 3.3 x 80 x 1.0714 = 282.9
  assert.match(r.items[4].value, /as you measured it/);
});
test('zero steps is zero everything; the goal table lists 5 goals', () => {
  const r = run({ steps: '0' });
  assert.equal(r.items[0].value, '0.00 km');
  assert.equal(r.items[2].value, '0 min');
  assert.equal(r.items[3].value, '0 kcal (0 above what you burn at rest)');
  assert.equal(r.table.rows.length, 5);
  assert.deepEqual(r.table.rows[1], ['5,000', '3.52 km', '44 min', '180 kcal']); // 3.519 km / 4.8 = 0.733 h
});
test('refuses negative, fractional or text steps, odd heights and weights, and unknown paces', () => {
  assert.throws(() => run({ steps: '-5' }), /at least 0/);
  assert.throws(() => run({ steps: '100.5' }), /whole number/);
  assert.throws(() => run({ steps: 'many' }), /valid number for Steps/);
  assert.throws(() => run({ steps: '9000000' }), /at most 500000/);
  assert.throws(() => run({ height: '17' }), /at least 100/);
  assert.throws(() => run({ height: '' }), /valid number for Height/);
  assert.throws(() => run({ step: 'long' }), /valid number for Step length/);
  assert.throws(() => run({ weight: '0' }), /at least 20/);
  assert.throws(() => run({ pace: 'sprint' }), /Choose a valid walking pace/);
});
