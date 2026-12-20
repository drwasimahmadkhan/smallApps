const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, deposit } = require('./logic.js');

const near = (a, b, tol = 0.005) => assert.ok(Math.abs(a - b) < tol, `${a} != ${b}`);

test('100,000 at 12% compounded quarterly for 1 year = 100,000 x 1.03^4 = 112,550.88', () => {
  const r = deposit(100000, 12, 12, 'compound', 'quarterly', 0);
  near(r.maturity, 112550.88);
  assert.equal(r.rows.length, 4);
  near(r.yieldPct, 12.550881, 1e-5);
});

test('with 10% tax on each credit the quarter grows by 2.7%: 1.027^4 = 1.1124533', () => {
  const r = deposit(100000, 12, 12, 'compound', 'quarterly', 10);
  near(r.maturity, 111245.33);
  near(r.taxTotal, r.gross / 10);
});

test('monthly payout: 1,000,000 at 12% gives 10,000 a month, 8,500 after 15% tax', () => {
  const c = spec.compute({ principal: '1,000,000', rate: '12', term: '1', unit: 'years', mode: 'payout', freq: 'monthly', tax: '15' });
  assert.equal(c.items[0].value, 'Rs 1,000,000.00');
  assert.equal(c.items[1].value, 'Rs 8,500.00');
  assert.equal(c.items[2].value, 'Rs 120,000.00');
  assert.equal(c.items[4].value, 'Rs 102,000.00');
  assert.equal(c.table.rows.length, 12);
});

test('simple profit by days and a part-period at the end', () => {
  // 500,000 x 10% x 90 / 365 = 12,328.77
  near(deposit(500000, 10, 0, 'maturity', 'monthly', 0, 90).maturity, 512328.77);
  // 4 months with quarterly compounding: 103,000 after the quarter, then 1 month at 1% = 1,030
  const r = deposit(100000, 12, 4, 'compound', 'quarterly', 0);
  near(r.maturity, 104030);
  assert.deepEqual(r.rows.map(x => x.label), ['Month 3', 'Month 4']);
});

test('refuses bad input with a friendly message', () => {
  const b = { principal: '100000', rate: '10', term: '1', unit: 'years', mode: 'compound', freq: 'monthly', tax: '0' };
  assert.throws(() => spec.compute({ ...b, principal: 'one lakh' }), /valid number/);
  assert.throws(() => spec.compute({ ...b, principal: '0' }), /greater than 0/);
  assert.throws(() => spec.compute({ ...b, unit: 'days', term: '30' }), /at maturity/);
  assert.throws(() => spec.compute({ ...b, unit: 'months', term: '2.5' }), /whole number of months/);
  assert.throws(() => spec.compute({ ...b, tax: '150' }), /at most 100/);
  assert.equal(spec.compute({ ...b, unit: 'years', term: '0.5' }).table.rows.length, 6);
});

test('payout yield is simple: 2 years of yearly payouts at 10%, no tax, = 10% a year', () => {
  const r = deposit(100000, 10, 24, 'payout', 'yearly', 0);
  near(r.yieldPct, 10);
  near(r.paidOut, 20000);
  assert.equal(r.maturity, 100000);
});
