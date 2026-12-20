const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parse, describe, nextRuns, parseStart, fmtRun } = require('./logic.js');

const runs = (e, from, n) => nextRuns(parse(e), parseStart(from), n).map(fmtRun);

test('every 15 minutes in office hours on weekdays, from Friday 18 Dec 2026 16:50', () => {
  // 1 Jan 2026 is a Thursday; 18 Dec is 351 days later (351 = 50 x 7 + 1), so a Friday
  assert.equal(describe(parse('*/15 9-17 * * 1-5')), 'Every 15 minutes, between 09:00 and 17:59, on Monday to Friday.');
  assert.deepEqual(runs('*/15 9-17 * * 1-5', '2026-12-18T16:50', 5),
    ['Fri 2026-12-18 17:00', 'Fri 2026-12-18 17:15', 'Fri 2026-12-18 17:30', 'Fri 2026-12-18 17:45', 'Mon 2026-12-21 09:00']);
});

test('yearly, leap day and a schedule that never runs', () => {
  assert.equal(describe(parse('@yearly')), 'At 00:00, on the 1st of January.');
  assert.deepEqual(runs('0 0 1 1 *', '2026-12-16T10:00', 1), ['Fri 2027-01-01 00:00']);
  assert.deepEqual(runs('0 0 29 2 *', '2026-12-16T10:00', 1), ['Tue 2028-02-29 00:00']);
  assert.deepEqual(runs('0 0 31 2 *', '2026-12-16T10:00', 3), []);
  const r = spec.compute({ expr: '0 0 30 2 *', from: '2026-12-16T10:00', count: '5' });
  assert.match(r.items[1].value, /^Never/);
});

test('day of month OR weekday when both are set; names and 7 = Sunday', () => {
  assert.equal(describe(parse('0 12 13 * 5')), 'At 12:00, on the 13th of the month or on Friday (either one is enough).');
  assert.deepEqual(runs('0 12 13 * 5', '2027-01-01T00:00', 4), ['Fri 2027-01-01 12:00', 'Fri 2027-01-08 12:00', 'Wed 2027-01-13 12:00', 'Fri 2027-01-15 12:00']);
  assert.deepEqual(parse('5 4 * * 7').dow, [0]);
  assert.deepEqual(parse('0 9 * jan-mar mon-fri').month, [1, 2, 3]);
  assert.equal(describe(parse('0 9,17 * * *')), 'At 09:00 and 17:00, every day.');
});

test('compute gives the description, next run and the gap to the one after', () => {
  const r = spec.compute({ expr: '30 2 * * 0', from: '2027-01-01T00:00', count: '3' });
  assert.equal(r.items[0].value, 'At 02:30, on Sunday.');
  assert.equal(r.items[1].value, 'Sun 2027-01-03 02:30');
  assert.equal(r.items[2].value, 'Sun 2027-01-10 02:30 (7 days later)');
  assert.equal(r.table.rows.length, 3);
});

test('refuses bad input with a friendly message', () => {
  const b = { from: '2027-01-01T00:00', count: '5' };
  assert.throws(() => spec.compute({ ...b, expr: '60 * * * *' }), /between 0 and 59/);
  assert.throws(() => spec.compute({ ...b, expr: '* * *' }), /5 fields/);
  assert.throws(() => spec.compute({ ...b, expr: '0 0 * * * *' }), /Remove the seconds/);
  assert.throws(() => spec.compute({ ...b, expr: '5-1 * * * *' }), /runs backwards/);
  assert.throws(() => spec.compute({ ...b, expr: '@reboot' }), /no repeating schedule/);
  assert.throws(() => spec.compute({ ...b, expr: '*/0 * * * *' }), /step/);
  assert.throws(() => spec.compute({ ...b, expr: '* * * * *', from: 'tomorrow' }), /YYYY-MM-DD/);
  assert.throws(() => spec.compute({ ...b, expr: '* * * * *', count: '500' }), /at most 100/);
});
