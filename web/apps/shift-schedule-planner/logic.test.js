const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
const base = { staff: 'Ali, Sara, Bilal, Hina, Usman, Ayesha, Kamran', shifts: 'Morning, Evening, Night', perShift: '2', start: '2026-12-14', week: '1' };

test('7 staff, 3 shifts of 2: day 1 and day 2 worked by hand', () => {
  const r = spec.compute(base);
  // Monday 14 Dec 2026. Day 1: cycle M,M,E,E,N,N,Off in staff order.
  assert.deepEqual(r.table.rows[0], ['2026-12-14', 'Monday', 'Ali, Sara', 'Bilal, Hina', 'Usman, Ayesha', 'Kamran']);
  // Day 2: everyone moves forward one place; Kamran comes back on Morning, Ayesha is off.
  assert.deepEqual(r.table.rows[1], ['2026-12-15', 'Tuesday', 'Ali, Kamran', 'Sara, Bilal', 'Hina, Usman', 'Ayesha']);
  assert.equal(r.table.rows[6][1], 'Sunday');
  assert.equal(r.items[3].value, '1');
  assert.equal(r.items[4].value, '6');
  assert.match(r.text, /^Ali: 6 shift\(s\) \(Morning 2, Evening 2, Night 2\), 1 day\(s\) off/);
});

test('6 staff, 3 single shifts, week 2 continues the cycle; 21 shifts: A, B and F work 4, C, D and E work 3', () => {
  const r = spec.compute({ staff: 'A\nB\nC\nD\nE\nF', shifts: 'M, E, N', perShift: '1', start: '2026-01-05', week: '2' });
  assert.deepEqual(r.table.rows[0], ['2026-01-05', 'Monday', 'F', 'A', 'B', 'C, D, E']);
  assert.equal(r.items[4].value, '3 to 4');
  assert.match(r.text, /A: 4 shift/);
  assert.match(r.text, /C: 3 shift\(s\) \(M 1, E 1, N 1\), 4 day/);
  assert.match(r.text, /F: 4 shift/);
  assert.equal(r.items[0].value, '2: 2026-01-05 to 2026-01-11');
});

test('exactly enough staff works but warns there are no days off', () => {
  const r = spec.compute({ staff: 'A, B', shifts: 'Day, Night', perShift: '1', start: '2026-02-27', week: '1' });
  assert.equal(r.items[3].value, '0');
  assert.match(r.note, /Nobody gets a day off/);
  assert.equal(r.table.rows[2][0], '2026-03-01'); // 2026 is not a leap year
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => spec.compute(Object.assign({}, base, { staff: 'A, B, C' })), /at least 6 people/);
  assert.throws(() => spec.compute(Object.assign({}, base, { perShift: '1.5' })), /whole number/);
  assert.throws(() => spec.compute(Object.assign({}, base, { perShift: '0' })), /at least 1/);
  assert.throws(() => spec.compute(Object.assign({}, base, { staff: 'Ali, ali, Sara, B, C, D, E' })), /appears twice/);
  assert.throws(() => spec.compute(Object.assign({}, base, { shifts: 'Morning, Off' })), /added for you/);
  assert.throws(() => spec.compute(Object.assign({}, base, { start: '2026-02-30' })), /not a real calendar date/);
  assert.throws(() => spec.compute(Object.assign({}, base, { week: '-1' })), /whole number/);
  assert.throws(() => spec.compute(Object.assign({}, base, { staff: '' })), /List the staff/);
});

test('a blank start date means today', () => {
  const r = spec.compute(Object.assign({}, base, { start: '' }));
  assert.equal(r.table.rows.length, 7);
  assert.match(r.items[0].value, /^1: \d{4}-\d{2}-\d{2} to /);
});
