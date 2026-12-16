const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseLine } = require('./logic.js');
const run = o => spec.compute(Object.assign({ lines: '', plain: 'min', times: '1' }, o));

test('2:30 + 1h 15m - 45m = 3:00 = 3.00 h = 180 minutes', () => {
  const r = run({ lines: '2:30\n+1h 15m\n-45m' });
  assert.equal(r.items[0].value, '3:00');
  assert.equal(r.items[1].value, '3.00');
  assert.equal(r.items[2].value, '180');
  assert.equal(r.items[3].value, '3 hours');
  assert.deepEqual(r.table.rows[2], [3, '-45m', '-0:45', '3:00']);
});

test('defaults: 2:30 + 1:45 - 0:20 + 0:50 = 4:45', () => {
  const r = spec.compute({ lines: spec.inputs[0].value, plain: 'min', times: '1' });
  assert.equal(r.items[0].value, '4:45');
  assert.equal(r.items[1].value, '4.75');
});

test('seconds, decimals, days and plain numbers', () => {
  assert.equal(run({ lines: '1:20:30\n0:40:45' }).items[0].value, '2:01:15');
  assert.equal(parseLine('1.5 h', 'min', 1), 5400);
  assert.equal(parseLine('2 hours 15 minutes', 'min', 1), 8100);
  assert.equal(parseLine('1d 2h', 'min', 1), 93600);
  assert.equal(parseLine('90', 'min', 1), 5400);
  assert.equal(parseLine('1.25', 'h', 1), 4500);
  assert.equal(run({ lines: '30h\n20h' }).items[3].value, '2 days, 2 hours');
});

test('multiply and negative totals: 7:45 a day x 22 days = 170:30; 1:15 - 2:00 = -0:45', () => {
  const r = run({ lines: '7:45', times: '22' });
  assert.equal(r.items[0].label, 'Total × 22');
  assert.equal(r.items[0].value, '170:30');
  assert.equal(r.items[1].value, '170.50');
  assert.equal(r.items[4].value, '7:45');
  const n = run({ lines: '1:15\n-2:00' });
  assert.equal(n.items[0].value, '-0:45');
  assert.equal(n.items[3].value, 'minus 45 minutes');
});

test('refuses unreadable durations with the line number', () => {
  assert.throws(() => run({ lines: '1:00\n2:75' }), /Line 2: minutes and seconds/);
  assert.throws(() => run({ lines: 'two hours' }), /Line 1: write a duration/);
  assert.throws(() => run({ lines: '3 weeks' }), /unknown unit "weeks"/);
  assert.throws(() => run({ lines: '1h 2h' }), /same unit appears twice/);
  assert.throws(() => run({ lines: '0x10' }), /unknown unit|write a duration/);
  assert.throws(() => run({ lines: '-' }), /sign with no time/);
  assert.throws(() => run({ lines: '1:00', times: '-2' }), /plain number to multiply/);
  assert.throws(() => run({ lines: ' ' }), /at least one duration/);
});
