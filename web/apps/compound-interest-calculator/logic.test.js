const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
test('annual compounding of a lump sum', () => {
  const r = app.grow(1000, 10, 2, 1, 0);
  assert.ok(Math.abs(r.balance - 1210) < 1e-9);
});
test('monthly compounding matches (1+r/12)^12n', () => {
  const r = app.grow(1000, 12, 1, 12, 0);
  assert.ok(Math.abs(r.balance - 1000 * Math.pow(1.01, 12)) < 1e-9);
});
test('deposits with zero rate just add up', () => {
  const r = app.grow(0, 0, 1, 12, 100);
  assert.equal(r.balance, 1200); assert.equal(r.interest, 0); assert.equal(r.yearly.length, 1);
});
