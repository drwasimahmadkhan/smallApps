const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
test('matches annuity-due formula', () => {
  const r = 0.01, n = 120, P = 10000;
  const fv = P * ((Math.pow(1 + r, n) - 1) / r) * (1 + r);
  const rows = app.project(P, 12, 10, 0);
  assert.ok(Math.abs(rows[9].balance - fv) < 1e-6);
  assert.equal(rows[9].invested, 1200000);
});
test('zero return keeps invested amount', () => { assert.equal(app.project(100, 0, 2, 0)[1].balance, 2400); });
test('step-up raises deposits yearly', () => {
  const rows = app.project(100, 0, 2, 10);
  assert.ok(Math.abs(rows[1].invested - (1200 + 1320)) < 1e-9);
});
test('rejects bad years', () => { assert.throws(() => app.spec.compute({ monthly: '1', rate: '1', years: '0', step: '0' }), /Years/); });
