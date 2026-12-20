const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, streaks, readDays } = require('./logic.js');
const L = require('../../shared/lib.js');
const DAYS = '2026-11-21 2\n2026-11-23 1\n2026-11-27 3\n2026-11-28 2\n2026-12-04 1\n2026-12-11 2';
const run = o => spec.compute(Object.assign({ start: '2026-11-20', today: '2026-12-17', days: DAYS, goal: '5' }, o));

test('by hand, Fri 20 Nov to Thu 17 Dec 2026 (28 days) with 6 drinking days', () => {
  const r = run({});
  assert.equal(r.items[0].value, '6 days (counting today)');            // 12 to 17 Dec
  assert.equal(r.items[1].value, '6 days, ending Thursday, 10 December 2026'); // 5 to 10 Dec, the first 6-day run
  assert.equal(r.items[2].value, '22 of 28 (78.6%)');
  assert.equal(r.items[3].value, '2 of 3');                                // weeks of 23 Nov (4 free), 30 Nov (6), 7 Dec (6)
  assert.equal(r.items[4].value, '11 on 6 days (average 1.8 a drinking day)');
});

test('weeks run Monday to Sunday; the first part week is marked, the current one can still make the goal', () => {
  const rows = run({}).table.rows;
  assert.deepEqual(rows[0], ['2026-11-16', '3 days (part week)', 2, 1, '2', 'Part week']);
  assert.deepEqual(rows[1], ['2026-11-23', '7 days', 4, 3, '6', 'No']);
  assert.deepEqual(rows[4], ['2026-12-14', '4 days (part week)', 4, 0, '0', 'Still possible']);
  // drinking on 15, 16 and 17 Dec leaves 1 free day + 3 to come = 4, below the goal of 5
  const late = run({ days: DAYS + '\n2026-12-15\n2026-12-16\n2026-12-17' }).table.rows.at(-1);
  assert.deepEqual(late, ['2026-12-14', '4 days (part week)', 1, 3, '0+', 'No']);
});

test('a drink today resets the streak; no drinks at all makes the whole period one streak', () => {
  assert.equal(run({ days: DAYS + '\n2026-12-17 1' }).items[0].value, 'Starts again tomorrow');
  const clean = run({ days: '' });
  assert.equal(clean.items[0].value, '28 days (counting today)');
  assert.equal(clean.items[2].value, '28 of 28 (100%)');
  const s = streaks(L.parseDate('2026-12-01'), L.parseDate('2026-12-01'), new Set(['2026-12-01']));
  assert.deepEqual([s.current, s.longest], [0, 0]);
});

test('reads dates with or without a drink count', () => {
  const m = readDays('2026-12-01\n2026-12-02 2.5', L.parseDate('2026-12-01'), L.parseDate('2026-12-31'));
  assert.deepEqual([...m], [['2026-12-01', null], ['2026-12-02', 2.5]]);
});

test('refuses bad dates and settings with a friendly message', () => {
  assert.throws(() => run({ days: '2026-12-18' }), /after today/);
  assert.throws(() => run({ days: '2026-11-01' }), /before the day you started/);
  assert.throws(() => run({ days: '5 Dec' }), /valid date/);
  assert.throws(() => run({ days: '2026-12-05 lots' }), /valid number/);
  assert.throws(() => run({ days: '2026-12-05 0' }), /0 drinks is alcohol-free/);
  assert.throws(() => run({ days: '2026-12-05 1\n2026-12-05 2' }), /listed twice/);
  assert.throws(() => run({ today: '2026-11-01' }), /on or after the start date/);
  assert.throws(() => run({ goal: '8' }), /at most 7/);
  assert.throws(() => run({ start: '2000-01-01' }), /at most 10 years/);
});

test('a comma or tab between the date and the count works too; a lone comma or missing date is refused', () => {
  const m = readDays('2026-12-01, 3\n2026-12-02\t2\n2026-12-03,', L.parseDate('2026-12-01'), L.parseDate('2026-12-31'));
  assert.deepEqual([...m], [['2026-12-01', 3], ['2026-12-02', 2], ['2026-12-03', null]]);
  assert.throws(() => run({ days: ', 3' }), /valid date for the date on line 1/);
  assert.throws(() => run({ days: '2026-12-05 1,5' }), /Commas in the drinks on line 1 may only group thousands/);
});
