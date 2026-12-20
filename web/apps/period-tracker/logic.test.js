const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const rows = [{ start: '2026-08-03', days: '5' }, { start: '2026-08-31', days: '4' }, { start: '2026-09-30', days: '6' }, { start: '2026-10-27', days: '5' }, { start: '2026-11-25', days: '' }];
const run = o => app.spec.compute(Object.assign({ rows, typical: '28', today: '2026-12-17', count: '3' }, o));

test('cycles 28, 30, 27, 29 average 28.5: next period 25 Nov + 29 = 24 Dec 2026', () => {
  const r = run({});
  assert.equal(r.items[0].value, 'Thursday, 24 December 2026');
  assert.equal(r.items[1].value, '7');
  assert.equal(r.items[2].value, '23'); // 25 Nov is day 1, 17 Dec is day 23
  assert.equal(r.items[3].value, '28.5 days (from 4 cycles; shortest 27, longest 30)');
  assert.equal(r.items[4].value, '5 days'); // (5 + 4 + 6 + 5) / 4
});
test('later predictions use whole multiples of the average (57 and 86 days), not rounded steps', () => {
  const r = run({});
  assert.deepEqual(r.table.rows[0], ['2026-12-24', '2026-12-28', '2026-12-05 to 2026-12-10']);
  assert.equal(r.table.rows[1][0], '2027-01-21');
  assert.equal(r.table.rows[2][0], '2027-02-19');
});
test('a late period, one logged period only, and a long gap left out of the average', () => {
  const late = run({ today: '2026-12-27' });
  assert.equal(late.items[1].label, 'Late by');
  assert.match(late.items[1].value, /^3 days/);
  const one = run({ rows: [{ start: '2026-12-01' }], typical: '30' });
  assert.equal(one.items[0].value, 'Thursday, 31 December 2026');
  assert.match(one.note, /Only one period logged/);
  const gap = run({ rows: [{ start: '2026-05-01' }, { start: '2026-08-01' }, { start: '2026-08-29' }, { start: '2026-09-28' }] });
  assert.equal(gap.items[3].value, '29 days (from 2 cycles; shortest 28, longest 30)'); // 92-day gap left out
  assert.match(gap.text, /92 days {2}\(left out\)/);
});
test('irregular cycles are flagged', () => {
  const r = run({ rows: [{ start: '2026-06-01' }, { start: '2026-06-24' }, { start: '2026-08-02' }], today: '2026-08-10' });
  assert.match(r.note, /vary by 16 days/); // 23 and 39 days
});
test('refuses bad input with friendly messages', () => {
  assert.throws(() => run({ rows: [{ start: '2026-11-01', days: 'five' }] }), /valid number for the period length on row 1/);
  assert.throws(() => run({ rows: [{ start: '2026-11-01' }, { start: '2026-11-04' }] }), /only 3 days apart/);
  assert.throws(() => run({ today: '2026-11-01' }), /before your last logged period/);
  assert.throws(() => run({ rows: [{ start: '2026-02-29' }] }), /not a real calendar date/);
  assert.throws(() => run({ rows: [] }), /at least one period/);
  assert.throws(() => run({ count: '100' }), /at most 12/);
});
