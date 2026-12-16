const test = require('node:test');
const assert = require('node:assert/strict');
const { calc, spec } = require('./logic.js');

test('X% of Y and X is what % of Y', () => {
  assert.equal(calc('of', 15, 200), 30);
  assert.equal(calc('what', 30, 200), 15);
});
test('percentage change uses the size of the starting value', () => {
  assert.equal(calc('change', 80, 100), 25);
  assert.equal(calc('change', 100, 80), -20);
  assert.equal(calc('change', -50, -25), 50);
});
test('add, subtract and reverse a percentage (117 incl. 17% tax was 100)', () => {
  assert.ok(Math.abs(calc('add', 100, 17) - 117) < 1e-9);
  assert.equal(calc('sub', 200, 25), 150);
  assert.ok(Math.abs(calc('reverse', 117, 17) - 100) < 1e-9);
});
test('defaults: 15% of 2,400 = 360, 2,040 remaining', () => {
  const r = spec.compute({ mode: 'of', a: '15', b: '2,400' });
  assert.equal(r.items[0].value, '360'); assert.equal(r.items[1].value, '2,040');
  assert.equal(spec.compute({ mode: 'change', a: '80', b: '60' }).items[1].label, 'Decrease');
});
test('division by zero and bad input', () => {
  assert.throws(() => calc('what', 1, 0), /cannot be zero/);
  assert.throws(() => calc('change', 0, 5), /cannot be zero/);
  assert.throws(() => calc('reverse', 5, -100), /above -100/);
  assert.throws(() => spec.compute({ mode: 'of', a: 'ten', b: '5' }), /valid number/);
  assert.throws(() => spec.compute({ mode: 'of', a: '1e300', b: '1e300' }), /too large/);
});
