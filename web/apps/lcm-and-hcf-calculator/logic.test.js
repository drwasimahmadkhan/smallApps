const test = require('node:test');
const assert = require('node:assert/strict');
const { calc, parse, factor } = require('./logic.js');
test('basic', () => { const r = calc(parse('12 18 30')); assert.equal(r.hcf, 6n); assert.equal(r.lcm, 180n); });
test('big numbers exact', () => { assert.equal(calc(parse('123456789012345678, 2')).lcm, 123456789012345678n); });
test('factors', () => { assert.equal(factor(360n), '2^3 × 3^2 × 5'); assert.equal(factor(97n), '97'); });
test('invalid', () => { assert.throws(() => parse('5'), /at least two/); assert.throws(() => parse('5, -2'), /not a positive/); assert.throws(() => parse('0 5'), /not a positive/); });
test('composite parts with large factors are split correctly', () => {
  assert.equal(factor(123456789012345678n), '2 × 3^3 × 21491747 × 106377431');
  assert.equal(factor(1n), '1');
});
test('compute: 12, 18, 30 -> HCF 6 = 2 × 3, LCM 180 = 2^2 × 3^2 × 5', () => {
  const { spec } = require('./logic.js');
  const r = spec.compute({ nums: '12, 18, 30' });
  assert.deepEqual(r.items.map(i => i.value), ['6', '180', '2 × 3', '2^2 × 3^2 × 5', 'No']);
  assert.deepEqual(r.table.rows[0], ['12', '2^2 × 3', '15']);
  assert.equal(spec.compute({ nums: '8 15' }).items[4].value, 'Yes');
});
test('re-audit: Euclid steps for HCF(252, 105) = 21 worked by hand', () => {
  const { spec, euclid } = require('./logic.js');
  assert.deepEqual(euclid([252n, 105n]), [['1', '252 = 2 × 105 + 42'], ['2', '105 = 2 × 42 + 21'], ['3', '42 = 2 × 21 + 0']]);
  const r = spec.compute({ nums: '252 105', show: 'euclid' });
  assert.equal(r.items[0].value, '21');
  assert.equal(r.items[1].value, '1260'); // 252 x 105 / 21
  assert.throws(() => spec.compute({ nums: '4 6', show: 'steps' }), /Choose a valid way to show the working/);
});
test('re-audit: a hard 30-digit semiprime is left unsplit quickly instead of freezing the page', () => {
  const t = Date.now();
  const s = factor(100000000000031n * 99999999999973n);
  assert.match(s, /too large to split quickly/);
  assert.ok(Date.now() - t < 5000);
});
