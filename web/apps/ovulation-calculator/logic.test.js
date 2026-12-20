const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ lmp: '2026-01-01', cycle: '28', luteal: '14', count: '3' }, o));

test('28-day cycle from 1 Jan 2026: ovulation 15 Jan (day 15), fertile 10-15 Jan, next period 29 Jan', () => {
  const r = run({});
  assert.equal(r.items[0].value, 'Thursday, 15 January 2026 (cycle day 15)');
  assert.equal(r.items[1].value, 'Saturday, 10 January 2026 to Thursday, 15 January 2026');
  assert.equal(r.items[2].value, '2026-01-13 to 2026-01-15');
  assert.equal(r.items[3].value, 'Thursday, 29 January 2026');
});
test('longer 32-day cycle moves ovulation to day 19 (19 Jan); later cycles chain on', () => {
  const r = run({ cycle: '32' });
  assert.match(r.items[0].value, /19 January 2026 \(cycle day 19\)/);
  // cycle 2 starts 1 Jan + 32 = 2 Feb, ovulates 2 Feb + 18 = 20 Feb; cycle 3 starts 6 Mar
  assert.deepEqual(r.table.rows[1], ['2026-02-02', '2026-02-15 to 2026-02-20', '2026-02-20', '2026-03-06']);
  assert.equal(r.table.rows[2][0], '2026-03-06');
});
test('a shorter luteal phase of 12 days moves ovulation later; window crosses a month end', () => {
  const r = run({ lmp: '2026-02-20', luteal: '12' });
  // next period 20 Feb + 28 = 20 Mar; ovulation 12 days before = 8 Mar (cycle day 17)
  assert.match(r.items[0].value, /8 March 2026 \(cycle day 17\)/);
  assert.match(r.items[1].value, /^Tuesday, 3 March 2026/);
});
test('refuses unreadable and out-of-range input with friendly messages', () => {
  assert.throws(() => run({ cycle: 'abc' }), /valid number for Cycle length/);
  assert.throws(() => run({ cycle: '60' }), /at most 45/);
  assert.throws(() => run({ cycle: '28.5' }), /whole number/);
  assert.throws(() => run({ lmp: '2026-02-30' }), /not a real calendar date/);
  assert.throws(() => run({ cycle: '20', luteal: '16' }), /luteal phase is too long/);
  assert.throws(() => run({ count: '0' }), /at least 1/);
});
