const test = require('node:test');
const assert = require('node:assert/strict');
const { build, nextRuns, parseStart, escapeCommand, list, spec } = require('./logic.js');
const base = { freq: 'daily', every: '15', time: '09:00', days: 'mon', dom: '1', month: '1', command: 'echo hi', start: '2026-12-16T10:07' };
// 16 December 2026 is a Wednesday (1 Jan 2026 is a Thursday; day 350 of the year is 349 days later = 49 weeks + 6 days).
const runs = (v, n) => nextRuns(build({ ...base, ...v }).sets, parseStart(v.start || base.start), n || 5).map(t => t.toISOString().slice(0, 16));

test('expressions for each choice', () => {
  assert.equal(build({ ...base, freq: 'minutes' }).expr, '*/15 * * * *');
  assert.equal(build({ ...base, freq: 'minutes', every: '1' }).expr, '* * * * *');
  assert.equal(build({ ...base, freq: 'hours', every: '6', time: '00:30' }).expr, '30 */6 * * *');
  assert.equal(build({ ...base, time: '02:30' }).expr, '30 2 * * *');
  assert.equal(build({ ...base, freq: 'weekdays' }).expr, '0 9 * * 1-5');
  assert.equal(build({ ...base, freq: 'weekly', days: 'Fri, mon,wed,Tuesday', time: '18:05' }).expr, '5 18 * * 1-3,5');
  assert.equal(build({ ...base, freq: 'monthly', dom: '15', time: '23:59' }).expr, '59 23 15 * *');
  assert.equal(build({ ...base, freq: 'yearly', dom: '14', month: '8' }).expr, '0 9 14 8 *');
  assert.equal(list([0, 1, 2, 3, 6]), '0-3,6');
});

test('next runs, counted on the calendar by hand', () => {
  assert.deepEqual(runs({ freq: 'minutes' }), ['2026-12-16T10:15', '2026-12-16T10:30', '2026-12-16T10:45', '2026-12-16T11:00', '2026-12-16T11:15']);
  // Wednesday 10:07 is past 09:00, so Thursday, Friday, then Monday 21st
  assert.deepEqual(runs({ freq: 'weekdays' }), ['2026-12-17T09:00', '2026-12-18T09:00', '2026-12-21T09:00', '2026-12-22T09:00', '2026-12-23T09:00']);
  // day 31: February, April are skipped
  assert.deepEqual(runs({ freq: 'monthly', dom: '31', time: '00:00' }), ['2026-12-31T00:00', '2027-01-31T00:00', '2027-03-31T00:00', '2027-05-31T00:00', '2027-07-31T00:00']);
  assert.deepEqual(runs({ freq: 'yearly', dom: '29', month: '2', time: '00:00' }, 2), ['2028-02-29T00:00', '2032-02-29T00:00']);
  // */7 restarts at :00 -> a 4-minute gap from :56
  assert.deepEqual(runs({ freq: 'minutes', every: '7', start: '2026-12-16T10:50' }, 3), ['2026-12-16T10:56', '2026-12-16T11:00', '2026-12-16T11:07']);
  // a run exactly at the start time is not "next"
  assert.deepEqual(runs({ start: '2026-12-16T09:00' }, 1), ['2026-12-17T09:00']);
});

test('warnings for uneven steps, short months and 29 February', () => {
  assert.match(build({ ...base, freq: 'minutes', every: '7' }).warn[0], /gap from :56 to :00 is 4 minutes/);
  assert.match(build({ ...base, freq: 'hours', every: '5', time: '00:00' }).warn[0], /last gap of the day is 4 hours/);
  assert.match(build({ ...base, freq: 'monthly', dom: '31' }).warn[0], /April, June, September and November/);
  assert.equal(build({ ...base, freq: 'minutes', every: '20' }).warn.length, 0);
});

test('full crontab line with % escaped', () => {
  assert.equal(escapeCommand('date +%Y-%m-%d'), 'date +\\%Y-\\%m-\\%d');
  assert.equal(escapeCommand('already \\% fine'), 'already \\% fine');
  const r = spec.compute({ ...base, freq: 'weekdays', command: 'tar czf /bk/$(date +%F).tgz /data' });
  assert.equal(r.text, '0 9 * * 1-5 tar czf /bk/$(date +\\%F).tgz /data');
  assert.equal(r.items[1].value, 'Monday to Friday at 09:00 (9:00 AM)');
  assert.equal(r.items[2].value, 'Thu 2026-12-17 09:00');
});

test('refuses bad input with friendly messages', () => {
  assert.throws(() => build({ ...base, time: '25:00' }), /between 00:00 and 23:59/);
  assert.throws(() => build({ ...base, time: '9am' }), /HH:MM/);
  assert.throws(() => build({ ...base, freq: 'minutes', every: '60' }), /at most 59/);
  assert.throws(() => build({ ...base, freq: 'minutes', every: '0x10' }), /whole number/);
  assert.throws(() => build({ ...base, freq: 'weekly', days: 'funday' }), /not a day/);
  assert.throws(() => build({ ...base, freq: 'yearly', dom: '30', month: '2' }), /February has only 29 days/);
  assert.throws(() => parseStart('2026-02-30T10:00'), /not a real calendar date/);
  assert.throws(() => spec.compute({ ...base, command: 'a\nb' }), /one line/);
});
