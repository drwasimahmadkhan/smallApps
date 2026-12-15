const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
test('no return: simple division', () => { assert.equal(app.needed(1200, 0, 12, 0), 100); });
test('existing savings reduce the gap', () => { assert.equal(app.needed(1200, 600, 12, 0), 50); });
test('with return the deposit grows to the goal', () => {
  const p = app.needed(10000, 0, 24, 6), r = 0.005;
  let b = 0; for (let i = 0; i < 24; i++) b = b * (1 + r) + p;
  assert.ok(Math.abs(b - 10000) < 1e-6);
});
test('already reached', () => { assert.equal(app.needed(100, 200, 5, 0), 0); });
test('months until', () => { assert.equal(app.monthsUntil('2026-01-15', '2026-07-15'), 6); assert.equal(app.monthsUntil('2026-01-15', '2026-07-16'), 7); });
test('past date rejected', () => { assert.throws(() => app.monthsUntil('2026-05-01', '2026-01-01'), /after today/); });
