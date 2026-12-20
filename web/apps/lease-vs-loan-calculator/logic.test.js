const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const base = { price: '1,000,000', months: '36', leaseMonthly: '25,000', leaseUpfront: '50,000', leaseEnd: '0', down: '200,000', rate: '12', loanMonths: '36', resale: '600,000', ownMonthly: '0', discount: '0' };

test('hand-checked: 36-month lease vs 800,000 loan at 12% for 36 months', () => {
  // lease = 50,000 + 25,000 x 36 = 950,000
  // EMI = 800,000 x 0.01 x 1.01^36 / (1.01^36 - 1) = 26,571.45; 36 x EMI = 956,572.12
  // loan net = 200,000 + 956,572.12 - 600,000 = 556,572.12; loan cheaper by 393,427.88
  const r = app.spec.compute(base);
  assert.equal(r.items[1].value, '950,000.00');
  assert.equal(r.items[2].value, '556,572.12');
  assert.equal(r.items[0].value, 'Buying on a loan is cheaper by 393,427.88');
  assert.equal(r.items[3].value, '26,571.45 a month for 36 months');
  assert.equal(r.items[4].value, '156,572.12');
  assert.equal(r.items[5].value, '0.00');
});

test('a longer loan leaves a balance owed at the end of the lease period', () => {
  // 60-month loan: EMI 17,795.56; after 36 payments the balance is the value of the
  // last 24 payments: 17,795.56 x (1 - 1.01^-24) / 0.01 = 378,037.93
  // net = 200,000 + 36 x 17,795.56 + 378,037.93 - 600,000 = 618,678.03
  const r = app.spec.compute({ ...base, loanMonths: '60' });
  assert.equal(r.items[5].value, '378,037.93');
  assert.equal(r.items[2].value, '618,678.03');
  assert.equal(r.items[4].label, 'Loan interest paid in 36 months');
  assert.equal(r.items[4].value, '218,678.03');
});

test('discount rate: 12 payments of 1,000 at 12% a year are worth 11,255.08 today', () => {
  const c = app.compare({ price: 100, months: 12, leaseMonthly: 1000, leaseUpfront: 0, leaseEnd: 0, down: 100, loanRatePct: 0, loanMonths: 12, resale: 0, ownMonthly: 0, discountPct: 12 });
  assert.equal(Math.round(c.lease.pv * 100) / 100, 11255.08);
  assert.equal(c.lease.total, 12000);
  // cash purchase: no loan, no installment
  assert.equal(c.loan.emi, 0);
  assert.equal(c.loan.total, 100);
});

test('running costs the lease covers are added to buying', () => {
  // 10,000 a month for 36 months = 360,000 more: 916,572.12, still under the lease's 950,000
  const r = app.spec.compute({ ...base, ownMonthly: '10,000' });
  assert.equal(r.items[2].value, '916,572.12');
  assert.equal(r.items[0].value, 'Buying on a loan is cheaper by 33,427.88');
  // a low resale value of 200,000: loan net = 200,000 + 956,572.12 - 200,000 = 956,572.12
  const low = app.spec.compute({ ...base, resale: '200,000' });
  assert.equal(low.items[0].value, 'Leasing is cheaper by 6,572.12');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, price: 'abc' }), /valid number for Price/);
  assert.throws(() => app.spec.compute({ ...base, down: '2,000,000' }), /down payment cannot be more/);
  assert.throws(() => app.spec.compute({ ...base, months: '0' }), /at least 1/);
  assert.throws(() => app.spec.compute({ ...base, loanMonths: '12.5' }), /whole number/);
  assert.throws(() => app.spec.compute({ ...base, rate: '-1' }), /at least 0/);
});
