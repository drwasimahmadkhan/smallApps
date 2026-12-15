const test = require('node:test');
const assert = require('node:assert/strict');
const { calc } = require('./logic.js');
test('modes', () => {
  assert.equal(calc('of', 15, 200), 30);
  assert.equal(calc('what', 30, 200), 15);
  assert.equal(calc('change', 80, 100), 25);
  assert.equal(calc('change', -50, -25), 50);
  assert.ok(Math.abs(calc('add', 100, 17) - 117) < 1e-9);
  assert.equal(calc('sub', 200, 25), 150);
  assert.ok(Math.abs(calc('reverse', 117, 17) - 100) < 1e-9);
});
test('division by zero', () => { assert.throws(() => calc('what', 1, 0), /cannot be zero/); assert.throws(() => calc('change', 0, 5), /cannot be zero/); });
