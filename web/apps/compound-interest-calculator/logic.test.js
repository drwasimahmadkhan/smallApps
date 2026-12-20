const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const near = (a, b, tol = 0.01) => assert.ok(Math.abs(a - b) < tol, `${a} != ${b}`);

test('annual compounding of a lump sum: 1,000 at 10% for 2 years = 1,210', () => {
  const r = app.grow(1000, 10, 2, 1, 0);
  near(r.balance, 1210, 1e-9);
  near(r.interest, 210, 1e-9);
});
test('monthly compounding: 1,000 at 12% for 1 year = 1,126.83', () => {
  near(app.grow(1000, 12, 1, 12, 0).balance, 1126.83);
});
test('quarterly compounding: 10,000 at 8% for 5 years = 10,000 x 1.02^20 = 14,859.47', () => {
  near(app.grow(10000, 8, 5, 4, 0).balance, 14859.47);
});
test('monthly deposits are an ordinary annuity: 100/month at 12% for 1 year = 1,268.25', () => {
  const r = app.grow(0, 12, 1, 12, 100);
  near(r.balance, 1268.25);
  assert.equal(r.deposits, 1200);
});
test('defaults: 100,000 + 10,000/month at 10% monthly for 10 years = 2,319,153.94', () => {
  const r = app.spec.compute({ principal: '100,000', deposit: '10,000', rate: '10', years: '10', freq: '12' });
  assert.equal(r.items[0].value, '2,319,153.94');
  assert.equal(r.items[1].value, '1,300,000.00');
  assert.equal(r.items[3].value, '10.471%');
  assert.equal(r.table.rows.length, 10);
});
test('zero rate just adds deposits; part years get a final row', () => {
  const r = app.grow(0, 0, 1.5, 12, 100);
  assert.equal(r.balance, 1800); assert.equal(r.interest, 0); assert.equal(r.yearly.length, 2);
});
test('effective annual rate of 12% compounded monthly is 12.6825%', () => {
  near(app.effectiveRate(12, 12), 12.6825, 1e-4);
});
test('rejects bad, negative and empty input with a friendly message', () => {
  const ok = { principal: '1000', deposit: '0', rate: '5', years: '1', freq: '12' };
  assert.throws(() => app.spec.compute({ ...ok, principal: 'abc' }), /valid number/);
  assert.throws(() => app.spec.compute({ ...ok, rate: '-5' }), /at least 0/);
  assert.throws(() => app.spec.compute({ ...ok, years: '0.01' }), /one month/);
  assert.throws(() => app.spec.compute({ ...ok, principal: '0' }), /starting amount or a monthly deposit/);
  assert.throws(() => app.spec.compute({ ...ok, freq: 'toString' }), /valid compounding frequency/);
  assert.throws(() => app.spec.compute({ ...ok, principal: '1e300' }), /at most/);
  assert.throws(() => app.spec.compute({ ...ok, deposit: 'some' }), /valid number for Monthly deposit/);
});
test('a blank deposit means none: 1,000 at 5% yearly for 1 year = 1,050', () => {
  const r = app.spec.compute({ principal: '1000', deposit: '', rate: '5', years: '1', freq: '1' });
  assert.equal(r.items[0].value, '1,050.00');
  assert.equal(r.items[2].value, '50.00');
});
