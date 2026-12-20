const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseTime } = require('./logic.js');
const P = (name, zone, start, end) => ({ name, zone, start, end });
const run = (people, date, len) => spec.compute({ people, date, len: len || '60' });
const LHR = P('Lahore', 'Asia/Karachi', '09:00', '17:00'), LON = P('London', 'Europe/London', '09:00', '17:00'), NYC = P('New York', 'America/New_York', '09:00', '17:00');

test('December: Lahore (UTC+5) and London (UTC+0) overlap 14:00–17:00 Lahore time = 09:00–12:00 London', () => {
  const r = run([LHR, LON], '2026-12-16');
  assert.equal(r.items[0].value, '14:00–17:00 (Lahore time)');
  assert.equal(r.items[1].value, '3 h 0 min');
  assert.equal(r.items[2].label, 'Earliest 60-minute meeting');
  assert.equal(r.items[2].value, 'Lahore 14:00 · London 09:00');
  assert.equal(r.table.rows.length, 24);
  assert.deepEqual(r.table.rows[14], ['14:00 ✓', '09:00 ✓', '2/2']);
});

test('July: London is on summer time (UTC+1), so the overlap grows to 13:00–17:00, 4 hours', () => {
  const r = run([LHR, LON], '2026-07-15');
  assert.equal(r.items[0].value, '13:00–17:00 (Lahore time)');
  assert.equal(r.items[1].value, '4 h 0 min');
});

test('no common slot for Lahore, London and New York: best is 2 of 3 at 14:00 Lahore time', () => {
  const r = run([LHR, LON, NYC], '2026-12-16');
  assert.equal(r.items[0].value, 'never at the same time on 2026-12-16');
  assert.equal(r.items[1].value, '0 h 0 min');
  assert.equal(r.items[2].value, 'No slot suits everyone');
  assert.equal(r.items[3].value, '2 of 3 (Lahore, London): Lahore 14:00 · London 09:00 · New York 04:00');
});

test('night shifts and the date line: windows that cross midnight are labelled', () => {
  // Lahore 22:00-06:00 = UTC 17:00-01:00 = London 17:00-01:00
  const r = run([P('Lahore night', 'Asia/Karachi', '22:00', '06:00'), P('London', 'Europe/London', '17:00', '01:00')], '2026-12-16');
  assert.equal(r.items[0].value, '00:00–06:00, 22:00–00:00 (next day) (Lahore night time)');
  assert.equal(r.items[1].value, '8 h 0 min');
  assert.equal(r.items[2].value, 'Lahore night 00:00 · London 19:00 (day before)');
  // overlap shorter than the meeting: 30 minutes shared, 60 asked
  const s = run([LHR, P('London', 'Europe/London', '09:00', '17:00'), P('Dubai', 'Asia/Dubai', '08:00', '13:30')], '2026-12-16');
  assert.equal(s.items[0].value, '14:00–14:30 (Lahore time)');
  assert.equal(s.items[2].value, 'No slot suits everyone');
  const k = run([LHR, P('Kathmandu', 'Asia/Kathmandu', '10:00', '18:00')], '2026-12-16', '30');
  assert.equal(k.items[0].value, '09:15–17:00 (Lahore time)'); // Kathmandu is UTC+5:45
});

test('times and limits are checked', () => {
  assert.equal(parseTime('9:05', 'x'), 545);
  assert.equal(parseTime('24:00', 'x'), 1440);
  assert.throws(() => run([LHR], '2026-12-16'), /at least two/);
  assert.throws(() => run([LHR, P('B', 'Europe/London', '9am', '5pm')], '2026-12-16'), /B start: enter a 24-hour time/);
  assert.throws(() => run([LHR, P('B', 'Europe/London', '09:00', '09:00')], '2026-12-16'), /same time/);
  assert.throws(() => run([LHR, P('B', 'Mars/Olympus', '09:00', '17:00')], '2026-12-16'), /choose a time zone/);
  assert.throws(() => run([LHR, LON], '2026-12-16', '50'), /multiple of 15/);
  assert.throws(() => run([LHR, LON], '2026-13-01'), /Enter a valid date|real calendar date/);
});
