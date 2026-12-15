const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
test('add and remove are inverses', () => {
  const g = app.addTax(1000, 18).gross; assert.equal(g, 1180);
  assert.ok(Math.abs(app.removeTax(g, 18).net - 1000) < 1e-9);
});
