const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ date: '1947-08-14', years: '5', today: '2026-12-17' }, o));

test('14 August 1947 was a Thursday, the 2nd Thursday of August, day 226', () => {
  const r = run({});
  assert.equal(r.items[0].value, 'Thursday');
  assert.equal(r.items[2].value, '2nd Thursday of August');
  assert.equal(r.items[3].value, '226 of 365'); // 31+28+31+30+31+30+31 = 212, +14
  assert.deepEqual(r.table.rows[0], ['1948', '1948-08-14', 'Saturday']); // 1948 is a leap year with 29 Feb before August: +2 days
});
test('well-known dates: 1 Jan 2000 Saturday (ISO week 52 of 1999); 25 Dec 1876 Monday; 17 Dec 2026 Thursday, week 51', () => {
  const y2k = run({ date: '2000-01-01' });
  assert.equal(y2k.items[0].value, 'Saturday');
  assert.equal(y2k.items[4].value, 'week 52 of 1999');
  assert.equal(y2k.items[3].value, '1 of 366 (leap year)');
  assert.equal(run({ date: '1876-12-25' }).items[0].value, 'Monday');
  const t = run({ date: '2026-12-17' });
  assert.equal(t.items[4].value, 'week 51 of 2026');
  assert.equal(t.items[3].value, '351 of 365');
  assert.equal(t.items[5].value, 'today');
});
test('days from today, the last weekday of a month, and 29 February in later years', () => {
  assert.equal(run({ date: '2026-12-31' }).items[5].value, 'in 14 days');
  assert.equal(run({ date: '2026-12-31' }).items[2].value, '5th (and last) Thursday of December');
  assert.equal(run({ date: '2026-12-16' }).items[5].value, '1 day ago');
  assert.equal(run({ date: '2026-12-29' }).items[4].value, 'week 53 of 2026'); // 2026 starts on a Thursday, so it has 53 ISO weeks
  const leap = run({ date: '2024-02-29', years: '4' });
  assert.deepEqual(leap.table.rows[0], ['2025', 'no 29 February', '28 Feb is a Friday']);
  assert.deepEqual(leap.table.rows[3], ['2028', '2028-02-29', 'Tuesday']);
});
test('refuses unreal dates and bad numbers with friendly messages', () => {
  assert.throws(() => run({ date: '2023-02-29' }), /not a real calendar date/);
  assert.throws(() => run({ date: '14/08/1947' }), /valid date for Date/);
  assert.throws(() => run({ years: 'ten' }), /valid number for Years to show/);
  assert.throws(() => run({ years: '100' }), /at most 50/);
  assert.throws(() => run({ today: '' }), /valid date for Today/);
});
