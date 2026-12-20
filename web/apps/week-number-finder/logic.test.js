const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { spec, isoWeek, weeksInYear, mondayOf, usWeek } = require('./logic.js');
const run = o => spec.compute(Object.assign({ date: '', year: '', week: '' }, o));
const D = L.parseDate;

test('Wednesday 16 Dec 2026: Thursday is day 351, (351 - 1) / 7 + 1 = week 51', () => {
  const r = run({ date: '2026-12-16' });
  assert.equal(r.items[0].value, 'Week 51 of 2026 (2026-W51)');
  assert.equal(r.items[1].value, 'Mon 14 Dec 2026 to Sun 20 Dec 2026');
  assert.equal(r.items[2].value, 'Wednesday, 16 December 2026 (day 3 of the ISO week, 2026-W51-3)');
  assert.equal(r.items[5].value, '350');
  assert.deepEqual(r.table.rows[6], ['Sunday', '2026-12-20']);
});

test('New Year edges: 1 Jan 2021 is in 2020-W53, 30 Dec 2024 is in 2025-W01, 1 Jan 2026 (Thursday) is W01', () => {
  assert.deepEqual(isoWeek(D('2021-01-01')), { year: 2020, week: 53, weekday: 5 });
  assert.deepEqual(isoWeek(D('2024-12-30')), { year: 2025, week: 1, weekday: 1 });
  assert.deepEqual(isoWeek(D('2026-01-01')), { year: 2026, week: 1, weekday: 4 });
  assert.match(run({ date: '2021-01-01' }).note, /belongs to week 53 of 2020/);
});

test('52 or 53 weeks: years starting on Thursday (2026, 2015) or leap years starting Wednesday (2020) have 53', () => {
  assert.equal(weeksInYear(2026), 53);
  assert.equal(weeksInYear(2015), 53);
  assert.equal(weeksInYear(2020), 53);
  assert.equal(weeksInYear(2027), 52);
  assert.equal(weeksInYear(2024), 52);
});

test('reverse lookup: 2026-W53 runs 28 Dec 2026 to 3 Jan 2027; 2025-W01 starts 30 Dec 2024', () => {
  const r = run({ year: '2026', week: '53' });
  assert.equal(r.items[1].value, 'Mon 28 Dec 2026 to Sun 3 Jan 2027');
  assert.equal(L.formatDate(mondayOf(2025, 1)), '2024-12-30');
  assert.equal(L.formatDate(mondayOf(2027, 1)), '2027-01-04');
});

test('US week numbers: 1 Jan is week 1; 3 Jan 2027 (a Sunday) starts week 2', () => {
  assert.equal(usWeek(D('2027-01-01')), 1);
  assert.equal(usWeek(D('2027-01-02')), 1);
  assert.equal(usWeek(D('2027-01-03')), 2);
  assert.equal(usWeek(D('2026-12-16')), 51); // Jan 1 2026 is Thursday (4): (349 + 4) / 7 = 50.4 -> 51
});

test('refuses bad dates, half-filled lookups and week 53 in a 52-week year', () => {
  assert.throws(() => run({ date: '2026-02-30' }), /real calendar date/);
  assert.throws(() => run({ year: '2027' }), /both the year and the week/);
  assert.throws(() => run({ year: '2027', week: '53' }), /only 52 ISO weeks/);
  assert.throws(() => run({ year: '27', week: '5' }), /four digits/);
  assert.throws(() => run({ year: '2027', week: '0' }), /at least 1/);
  assert.throws(() => run({ year: '2027', week: '1.5' }), /whole number/);
});
