const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { spec, count, parseHolidays } = require('./logic.js');
const run = o => spec.compute(Object.assign({ start: '2026-12-01', end: '2026-12-31', weekend: '0,6', holidays: '', includeStart: true }, o));

test('December 2026: 31 days from Tuesday 1st = 23 weekdays, minus Friday 25 Dec = 22 working days', () => {
  const r = run({ holidays: '2026-12-25 Quaid-e-Azam Day\n2027-01-01 New Year' });
  assert.equal(r.items[0].value, '22');
  assert.equal(r.items[1].value, '31');
  assert.equal(r.items[2].value, '8');
  assert.equal(r.items[3].value, '1');
  assert.equal(r.items[4].value, '4 weeks and 2 days (5-day weeks)');
  assert.deepEqual(r.table.rows, [['2026-12-25', 'Friday', 'Quaid-e-Azam Day', 'Working day removed']]);
});

test('other weekends: Sunday-only December 2026 has 27 working days; Friday-Saturday weekend 23 minus none', () => {
  // Sundays in Dec 2026: 6, 13, 20, 27 -> 31 - 4 = 27
  assert.equal(run({ weekend: '0' }).items[0].value, '27');
  // Fridays 4, 11, 18, 25 and Saturdays 5, 12, 19, 26 -> 31 - 8 = 23; the 25th is already a weekend
  const r = run({ weekend: '5,6', holidays: '2026-12-25 Quaid-e-Azam Day' });
  assert.equal(r.items[0].value, '23');
  assert.equal(r.items[3].value, '0 (1 more fell on a weekend)');
});

test('start date can be left out; same day counts as one; blank dates mean today', () => {
  const s = L.parseDate('2026-12-14'), e = L.parseDate('2026-12-18'); // Monday to Friday
  assert.equal(count(s, e, [0, 6], new Map(), true).work, 5);
  assert.equal(count(s, e, [0, 6], new Map(), false).work, 4);
  assert.equal(count(s, s, [0, 6], new Map(), true).work, 1);
  assert.equal(count(L.parseDate('2026-12-19'), L.parseDate('2026-12-20'), [0, 6], new Map(), true).work, 0);
  assert.equal(run({ start: '', end: '' }).items[1].value, '1');
});

test('holiday list: names optional, duplicates merged, comments skipped', () => {
  const h = parseHolidays('2026-12-25 - Quaid Day\n# Eid to be added\n2026-12-25\n\n2027-03-23: Pakistan Day');
  assert.equal(h.size, 2);
  assert.equal(h.get('2026-12-25'), 'Quaid Day');
  assert.equal(parseHolidays('2026-12-25').get('2026-12-25'), 'Holiday');
  assert.equal(h.get('2027-03-23'), 'Pakistan Day');
});

test('refuses reversed ranges, bad dates, bad holidays and unknown weekends', () => {
  assert.throws(() => run({ start: '2026-12-31', end: '2026-12-01' }), /before the start/);
  assert.throws(() => run({ end: '2026-02-30' }), /real calendar date/);
  assert.throws(() => run({ holidays: '25/12/2026 Quaid Day' }), /holiday on line 1/);
  assert.throws(() => run({ weekend: '0,1,2,3,4,5,6' }), /weekend days/);
  assert.throws(() => run({ start: '1900-01-01', end: '2026-01-01' }), /100 years/);
});
