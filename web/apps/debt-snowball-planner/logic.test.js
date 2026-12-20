const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, simulate } = require('./logic.js');

test('0% debts: A 500 and B 1,000, minimums 50 each plus 100 extra = 200 a month', () => {
  // A gets 150 a month: 500 = 150 + 150 + 150 + 50, cleared in month 4; all 1,500 cleared in 1,500 / 200 = 7.5 -> month 8
  const r = simulate([{ balance: 500, apr: 0, min: 50 }, { balance: 1000, apr: 0, min: 50 }], 100, 'snowball');
  assert.equal(r.months, 8);
  assert.deepEqual(r.paidOff, [4, 8]);
  assert.equal(r.totalInterest, 0);
  assert.ok(Math.abs(r.totalPaid - 1500) < 1e-9);
});

test('interest by hand: 1,000 at 12% paying 600 a month', () => {
  // month 1: +10 interest -> 1,010, pay 600 -> 410; month 2: +4.10 -> 414.10, paid off. Interest 14.10
  const r = simulate([{ balance: 1000, apr: 12, min: 600 }], 0, 'snowball');
  assert.equal(r.months, 2);
  assert.ok(Math.abs(r.totalInterest - 14.10) < 1e-9);
});

test('snowball clears the small debt first; avalanche pays less interest', () => {
  const debts = [{ balance: 1000, apr: 0, min: 100 }, { balance: 2000, apr: 24, min: 100 }];
  const snow = simulate(debts, 300, 'snowball');
  const ava = simulate(debts, 300, 'avalanche');
  assert.equal(snow.paidOff[0], 3);           // 400 + 400 + 200
  assert.deepEqual(ava.order, [1, 0]);        // highest rate first
  assert.ok(ava.totalInterest < snow.totalInterest);
});

test('compute shows payoff month from the start date and the other method', () => {
  const r = spec.compute({ debts: [{ name: 'A', balance: '500', apr: '0', min: '50' }, { name: 'B', balance: '1000', apr: '0', min: '50' }], extra: '100', method: 'snowball', start: '2027-01-01' });
  assert.equal(r.items[0].value, 'August 2027');    // 8th payment: Jan + 7 months
  assert.equal(r.items[1].value, '8 (0y 8m)');
  assert.deepEqual(r.table.rows[0], [1, 'A', '500', '0', 'April 2027', 4, '0']);
  assert.match(r.items[5].value, /^8 months, interest Rs 0 \(same interest\)/);
});

test('refuses bad input with a friendly message', () => {
  const base = { debts: [{ name: 'Card', balance: '100,000', apr: '36', min: '2,000' }], extra: '0', method: 'snowball', start: '2027-01-01' };
  assert.throws(() => spec.compute(base), /do not cover the first month's interest/); // 3,000 interest > 2,000
  assert.throws(() => spec.compute({ ...base, debts: [{ name: 'Card', balance: 'abc', apr: '1', min: '1' }] }), /Card balance/);
  assert.throws(() => spec.compute({ ...base, debts: [] }), /at least one debt/);
  assert.throws(() => spec.compute({ ...base, extra: '5000', start: '2027-02-30' }), /real calendar date/);
  assert.throws(() => spec.compute({ ...base, debts: [{ name: 'Card', balance: '1000', apr: '0', min: '0' }] }), /above 0/);
});
