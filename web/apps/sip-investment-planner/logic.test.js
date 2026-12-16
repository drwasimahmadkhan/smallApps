const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const near = (a, b, tol = 0.01) => assert.ok(Math.abs(a - b) < tol, `${a} != ${b}`);

test('10,000/month at 12% for 10 years = 2,323,390.76 (annuity-due SIP formula)', () => {
  // FV = P x ((1+i)^n - 1)/i x (1+i), i = 1%, n = 120, worked out by hand
  const rows = app.project(10000, 12, 10, 0);
  near(rows[9].balance, 2323390.76);
  assert.equal(rows[9].invested, 1200000);
});
test('one year of 1,000/month at 12% = 12,809.33', () => {
  near(app.project(1000, 12, 1, 0)[0].balance, 12809.33);
});
test('zero return keeps the invested amount', () => {
  const rows = app.project(100, 0, 2, 0);
  assert.equal(rows[1].balance, 2400);
  assert.equal(rows[1].invested, 2400);
});
test('10% step-up: year 2 deposits 1,100/month, value 28,524.13 at 12%', () => {
  const rows = app.project(1000, 12, 2, 10);
  near(rows[1].deposit, 1100, 1e-9);
  near(rows[1].invested, 12000 + 13200, 1e-9);
  near(rows[1].balance, 28524.13);
});
test('compute shows value, invested and gains for the defaults', () => {
  const r = app.spec.compute({ monthly: '10,000', rate: '12', years: '10', step: '0' });
  assert.equal(r.items[0].value, '2,323,390.76');
  assert.equal(r.items[2].value, '1,123,390.76');
  assert.equal(r.table.rows.length, 10);
});
test('rejects bad input with a friendly message', () => {
  const ok = { monthly: '1000', rate: '12', years: '5', step: '0' };
  assert.throws(() => app.spec.compute({ ...ok, years: '0' }), /Years/);
  assert.throws(() => app.spec.compute({ ...ok, years: '2.5' }), /whole number/);
  assert.throws(() => app.spec.compute({ ...ok, monthly: '-5' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...ok, rate: 'x' }), /valid number/);
});
