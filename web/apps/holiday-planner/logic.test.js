const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));

test('two-week example by hand: holiday Thu 7 Jan 2027; 1 leave day on Fri 8 Jan gives Thu 7 to Sun 10 (4 days)', () => {
  const v = { from: '2027-01-04', to: '2027-01-17', weekend: 'satsun', leave: '1', maxLeave: '5', holidays: '2027-01-07 Test Day' };
  const r = app.spec.compute(v);
  assert.deepEqual(r.table.rows, [['2027-01-07 to 2027-01-10', 'Fri 8 Jan', 1, 4, 'Test Day']]);
  assert.equal(r.items[0].value, '1 of 1 day');
  // with 2 days the second goes to Wed 6 Jan (joins the same break: Wed 6 to Sun 10), not to a plain long weekend
  const r2 = app.spec.compute(Object.assign(v, { leave: '2' }));
  assert.deepEqual(r2.table.rows, [['2027-01-06 to 2027-01-10', 'Wed 6 Jan, Fri 8 Jan', 2, 5, 'Test Day']]);
});

test('Pakistan 2027 example, 4 leave days: Tue 9 Mar (Eid ul Fitr, 6 days), Fri 14 May (Eid ul Adha, 6), Fri 11 Jun (Ashura, 5), Thu 4 Feb (Kashmir Day, 4)', () => {
  const r = app.spec.compute(Object.assign(defaults(), { leave: '4' }));
  assert.deepEqual(r.table.rows.map(x => [x[0], x[1], x[3]]), [
    ['2027-02-04 to 2027-02-07', 'Thu 4 Feb', 4], ['2027-03-09 to 2027-03-14', 'Tue 9 Mar', 6],
    ['2027-05-14 to 2027-05-19', 'Fri 14 May', 6], ['2027-06-11 to 2027-06-15', 'Fri 11 Jun', 5]]);
  assert.equal(r.items[1].value, '21 days in 4 breaks');
  assert.match(r.items[3].value, /^Labour Day \(Sat 1 May\); Independence Day \(Sat 14 Aug\)/);
});

test('defaults: 10 leave days grow the Eid breaks (Sat 6 to Sun 14 Mar, Thu 13 to Sun 23 May)', () => {
  const r = app.spec.compute(defaults());
  assert.equal(r.items[0].value, '10 of 10 days');
  assert.equal(r.items[1].value, '37 days in 6 breaks'); // 4 + 9 + 4 + 11 + 5 + 4
  assert.equal(r.items[2].value, '11 days, Thu 13 May to Sun 23 May');
  assert.equal(r.table.rows[1][1], 'Mon 8 Mar, Tue 9 Mar');
});

test('Friday weekend, no leave, and dates outside the plan', () => {
  const v = { from: '2027-01-03', to: '2027-01-09', weekend: 'fri', leave: '1', maxLeave: '3', holidays: '2027-01-07 Holiday\n2026-12-25 Old one' };
  const r = app.spec.compute(v);
  assert.deepEqual(r.table.rows[0].slice(0, 4), ['2027-01-06 to 2027-01-08', 'Wed 6 Jan', 1, 3]);
  assert.equal(r.items[4].value, '1 holiday line outside the dates you are planning');
  const none = app.spec.compute(Object.assign(v, { leave: '0' }));
  assert.equal(none.table.rows.length, 0);
  assert.equal(none.items[1].value, '0 days in 0 breaks');
});

test('bad input is refused with a friendly message', () => {
  const v = () => Object.assign(defaults(), { holidays: '' });
  assert.throws(() => app.spec.compute(Object.assign(v(), { holidays: '14 Aug Independence' })), /holiday date on line 1/);
  assert.throws(() => app.spec.compute(Object.assign(v(), { holidays: '2027-02-30 Bad' })), /real calendar date/);
  assert.throws(() => app.spec.compute(Object.assign(v(), { holidays: '2027-03-12 to 2027-03-10 Eid' })), /end date is before/);
  assert.throws(() => app.spec.compute(Object.assign(v(), { to: '2026-12-01' })), /before the plan-from date/);
  assert.throws(() => app.spec.compute(Object.assign(v(), { to: '2031-01-01' })), /at most 3 years/);
  assert.throws(() => app.spec.compute(Object.assign(v(), { leave: '-1' })), /at least 0/);
  assert.throws(() => app.spec.compute(Object.assign(v(), { leave: 'ten' })), /valid number/);
  assert.throws(() => app.spec.compute(Object.assign(v(), { maxLeave: '0' })), /at least 1/);
  assert.throws(() => app.spec.compute(Object.assign(v(), { weekend: 'mon' })), /Choose a valid weekend/);
});
