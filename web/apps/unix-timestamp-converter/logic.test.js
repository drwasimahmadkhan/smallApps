const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

test('seconds and milliseconds detection', () => {
  assert.equal(app.fromTimestamp('0').iso, '1970-01-01T00:00:00.000Z');
  assert.equal(app.fromTimestamp('1700000000').iso, '2023-11-14T22:13:20.000Z');
  assert.equal(app.fromTimestamp('1700000000000').unit, 'milliseconds');
  assert.equal(app.fromTimestamp('1700000000000').iso, '2023-11-14T22:13:20.000Z');
});
test('microseconds and nanoseconds are recognised', () => {
  assert.equal(app.fromTimestamp('1700000000123456').iso, '2023-11-14T22:13:20.123Z');
  assert.equal(app.fromTimestamp('1700000000123456789').unit, 'nanoseconds');
  assert.equal(app.fromTimestamp('86400', 'milliseconds').iso, '1970-01-01T00:01:26.400Z');
});
test('negative timestamps are before 1970', () => { assert.equal(app.fromTimestamp('-86400').iso, '1969-12-31T00:00:00.000Z'); });
test('date to timestamp in UTC and with offsets', () => {
  assert.equal(app.toTimestamp('2023-11-14T22:13:20Z').seconds, 1700000000);
  assert.equal(app.toTimestamp('2023-11-15 03:13:20+05:00').seconds, 1700000000);
  assert.equal(app.toTimestamp('2023-11-14 22:13:20').seconds, 1700000000); // no zone = UTC
  assert.equal(app.toTimestamp('2024-02-29').seconds, 1709164800);
});
test('defaults: 1765800000 is 2025-12-15T12:00:00Z, a Monday', () => {
  const r = app.spec.compute({ mode: 'from', ts: '1765800000', unit: 'auto', date: '' });
  assert.equal(r.items[0].value, '2025-12-15T12:00:00.000Z');
  assert.equal(r.items[4].value, 'Monday, 15 December 2025');
  assert.equal(r.items[2].value, '2025-12-15 17:00:00'); // 12:00 UTC + 5 h
});
test('early years stay as written; offsets are checked', () => {
  // 0001-01-01 is 62,135,596,800 s before 1970 (the well-known .NET DateTime.MinValue offset)
  assert.equal(app.toTimestamp('0001-01-01').seconds, -62135596800);
  const y50 = app.toTimestamp('0050-06-01T12:00:00Z');
  assert.equal(app.fromTimestamp(String(y50.ms), 'milliseconds').iso, '0050-06-01T12:00:00.000Z');
  assert.equal(app.toTimestamp('2023-11-15 12:13:20+14:00').seconds, 1700000000);
  assert.equal(app.toTimestamp('2023-11-14T12:13:20-1000').seconds, 1700000000);
  assert.throws(() => app.toTimestamp('2023-11-14T22:13:20+15:00'), /between -14:00 and \+14:00/);
  assert.throws(() => app.toTimestamp('2023-11-14T22:13:20+05:60'), /between -14:00 and \+14:00/);
});
test('bad dates and timestamps', () => {
  assert.throws(() => app.spec.compute({ mode: 'back', ts: '1', unit: 'auto', date: '' }), /Choose a valid conversion direction/);
  assert.throws(() => app.fromTimestamp('5', 'hours'), /Choose a timestamp unit/);
  assert.throws(() => app.toTimestamp('yesterday'), /Enter a date/);
  assert.throws(() => app.toTimestamp('2023-02-29T00:00Z'), /real date/);
  assert.throws(() => app.fromTimestamp('abc'), /valid number/);
  assert.throws(() => app.fromTimestamp('1e300', 'seconds'), /out of range/);
});
