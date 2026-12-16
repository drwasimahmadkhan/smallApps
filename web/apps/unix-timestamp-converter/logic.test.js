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
  assert.equal(r.items[3].value, 'Monday, 15 December 2025');
});
test('bad dates and timestamps', () => {
  assert.throws(() => app.toTimestamp('yesterday'), /Enter a date/);
  assert.throws(() => app.toTimestamp('2023-02-29T00:00Z'), /real date/);
  assert.throws(() => app.fromTimestamp('abc'), /valid number/);
  assert.throws(() => app.fromTimestamp('1e300', 'seconds'), /out of range/);
});
