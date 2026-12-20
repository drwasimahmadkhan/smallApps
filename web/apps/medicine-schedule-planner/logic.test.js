const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const meds = [{ name: 'Panadol 500 mg', dose: '1 tablet', freq: 'd3', food: 'after', for: '3' }, { name: 'Amoxicillin 500 mg', dose: '1 capsule', freq: 'h8', food: 'any', for: '' },
  { name: 'Vitamin D', dose: '1 sachet', freq: 'week', food: 'with', for: '' }];
const run = o => app.spec.compute(Object.assign({ start: '2026-12-21', days: '7', wake: '07:00', bed: '22:00', meds }, o));
const times = (freq, wake, bed) => app.offsets(freq, bed - wake).map(o => { const m = wake + o; return String(Math.floor(m / 60) % 24).padStart(2, '0') + ':' + String(m % 60).padStart(2, '0'); });

test('spacing within 07:00-22:00 (15 waking hours) worked by hand', () => {
  assert.deepEqual(times('d2', 420, 1320), ['07:00', '19:00']); // 12 h apart fits
  assert.deepEqual(times('d3', 420, 1320), ['07:00', '14:30', '22:00']); // 8 h x 2 = 16 h does not fit: 15 h / 2 = 7.5 h
  assert.deepEqual(times('d4', 420, 1320), ['07:00', '12:00', '17:00', '22:00']); // 15 h / 3 = 5 h
  assert.deepEqual(times('h8', 420, 1320), ['07:00', '15:00', '23:00']);
  assert.deepEqual(times('h6', 420, 1320), ['07:00', '13:00', '19:00', '01:00']);
});
test('default chart: 3 Panadol a day for 3 days, 3 Amoxicillin a day for 7, Vitamin D on day 1 only', () => {
  const r = run({});
  // slots sorted by time from waking: 07:00 P, 07:00 A, 07:00 D, 14:30 P, 15:00 A, 22:00 P, 23:00 A
  assert.deepEqual(r.table.columns.slice(2), ['07:00 Panadol 500 mg', '07:00 Amoxicillin 500 mg', '07:00 Vitamin D', '14:30 Panadol 500 mg', '15:00 Amoxicillin 500 mg', '22:00 Panadol 500 mg', '23:00 Amoxicillin 500 mg']);
  assert.equal(r.items[1].value, String(9 + 21 + 1)); // 3x3 + 3x7 + 1
  assert.deepEqual(r.table.rows[3], ['Day 4', 'Thu 2026-12-24', '', '☐', '', '', '☐', '', '☐']);
  assert.equal(r.items[2].value, 'Sunday, 27 December 2026');
  assert.match(r.items[3].value, /^23:00 \(set an alarm/);
});
test('weekly medicine repeats every 7 days; am/pm times and an overnight bedtime work', () => {
  const r = run({ days: '15', wake: '9:30 am', bed: '1:00 am', meds: [{ name: 'Vitamin D', freq: 'week' }, { name: 'Melatonin', freq: 'bed' }] });
  const col = r.table.columns.indexOf('09:30 Vitamin D');
  assert.deepEqual(r.table.rows.map(x => x[col]).map((c, i) => c ? i + 1 : 0).filter(Boolean), [1, 8, 15]);
  assert.ok(r.table.columns.includes('01:00 Melatonin'));
  assert.equal(r.items[3].value, 'none'); // bedtime dose is at bedtime, not while asleep
  const w = run({ days: '10', meds: [{ name: 'Vitamin D', freq: 'week' }] });
  assert.equal(w.items[2].value, 'Monday, 28 December 2026'); // doses on day 1 and day 8 of a 10-day chart from 21 Dec
  assert.equal(w.items[1].value, '2');
});
test('refuses bad input with friendly messages', () => {
  assert.throws(() => run({ days: 'week' }), /valid number for Days to chart/);
  assert.throws(() => run({ meds: [{ name: 'X', freq: 'd2', for: 'ten' }] }), /valid number for the days for X/);
  assert.throws(() => run({ meds: [{ name: 'X', freq: 'd2', for: '10' }] }), /Raise "Days to chart"/);
  assert.throws(() => run({ wake: '25:00' }), /wake-up time like 07:00/);
  assert.throws(() => run({ bed: '09:00' }), /at least 6 hours/);
  assert.throws(() => run({ meds: [{ name: '', dose: '1 tablet' }] }), /enter the medicine name/);
  assert.throws(() => run({ meds: [] }), /at least one medicine/);
  assert.throws(() => run({ meds: [{ name: 'X', freq: 'hourly' }] }), /Choose a valid "how often"/);
});
