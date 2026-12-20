const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const run = (lines, unit, offset) => app.spec.compute({ lines, unit: unit || 'auto', offset: offset === undefined ? '+05:00' : offset });

test('well-known timestamps (seconds) in UTC and Pakistan time', () => {
  const r = run('1700000000\n1000000000\n0');
  // 1,700,000,000 s = 2023-11-14 22:13:20 UTC = 2023-11-15 03:13:20 PKT (a Wednesday)
  assert.deepEqual(r.table.rows[0].slice(1, 5), ['timestamp in seconds (detected)', '2023-11-14T22:13:20Z', '2023-11-15 03:13:20 +05:00', 'Wednesday']);
  // 1,000,000,000 s = 2001-09-09 01:46:40 UTC, a Sunday
  assert.equal(r.table.rows[1][2], '2001-09-09T01:46:40Z');
  assert.equal(r.table.rows[2][2], '1970-01-01T00:00:00Z');
  assert.equal(r.items[2].value, '1970-01-01T00:00:00Z');
  assert.equal(r.items[3].value, '2023-11-14T22:13:20Z');
});

test('milliseconds, microseconds and nanoseconds keep every digit', () => {
  const r = run('1700000000123\n1700000000123456\n1700000000123456789');
  assert.equal(r.table.rows[0][2], '2023-11-14T22:13:20.123Z');
  assert.equal(r.table.rows[1][2], '2023-11-14T22:13:20.123456Z');
  assert.equal(r.table.rows[2][2], '2023-11-14T22:13:20.123456789Z');
  assert.equal(r.table.rows[2][5], '1700000000.123456789');
  assert.equal(r.table.rows[2][6], '1700000000123');
});

test('before 1970 and a forced unit', () => {
  const r = run('-1\n-86400\n86400000', 's', '0');
  assert.equal(r.table.rows[0][2], '1969-12-31T23:59:59Z');
  assert.equal(r.table.rows[1][2], '1969-12-31T00:00:00Z');
  // forced seconds: 86,400,000 s = 1000 days after 1970-01-01 = 1972-09-27
  assert.equal(r.table.rows[2][2], '1972-09-27T00:00:00Z');
  assert.equal(r.table.rows[0][6], '-1000');
});

test('dates back to epoch: a date without a zone is read at the chosen offset', () => {
  // 2026-12-16 00:00 UTC = 1,767,225,600 (2026-01-01) + 349 days x 86,400 = 1,797,379,200; at +05:00 it is 5 hours earlier
  const r = run('2026-12-16 00:00\n2026-12-16T00:00:00Z\n2026-12-16T00:00:00-0330\n2026-02-30');
  assert.equal(r.table.rows[0][5], '1797361200');
  assert.equal(r.table.rows[1][5], '1797379200');
  assert.equal(r.table.rows[2][5], String(1797379200 + 3.5 * 3600));
  assert.equal(r.table.rows[3][1], 'Could not read: not a real date or time');
  assert.equal(r.items[0].value, '3 of 4 lines');
});

test('offsets are parsed and checked', () => {
  assert.equal(app.parseOffset('+05:00'), 300);
  assert.equal(app.parseOffset('UTC-3:30'), -210);
  assert.equal(app.parseOffset('+0545'), 345);
  assert.equal(app.parseOffset(''), 0);
  assert.equal(app.parseOffset('0'), 0);
  assert.equal(app.parseOffset('5'), 300);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run('   '), /at least one timestamp/);
  assert.throws(() => run('hello\nworld'), /None of the lines/);
  assert.throws(() => run('1700000000', 'auto', '+25:00'), /between -12:00 and \+14:00/);
  assert.throws(() => run('1700000000', 'auto', 'PKT'), /UTC offset like \+05:00/);
  const r = run('99999999999999999999999\n1');
  assert.match(r.table.rows[0][1], /outside the range/);
});
