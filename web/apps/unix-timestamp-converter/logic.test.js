const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
test('seconds and milliseconds detection', () => {
  assert.equal(app.fromTimestamp('0').iso, '1970-01-01T00:00:00.000Z');
  assert.equal(app.fromTimestamp('1700000000').iso, '2023-11-14T22:13:20.000Z');
  assert.equal(app.fromTimestamp('1700000000000').unit, 'milliseconds');
});
test('date to timestamp', () => { assert.equal(app.toTimestamp('2023-11-14T22:13:20Z').seconds, 1700000000); });
test('bad date', () => { assert.throws(() => app.toTimestamp('yesterday'), /Enter a date/); });
