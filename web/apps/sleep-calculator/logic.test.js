const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseTime, clock } = require('./logic.js');
const run = o => spec.compute(Object.assign({ mode: 'wake', time: '06:30', latency: '15', cycle: '90' }, o));

test('wake at 06:30: 5 cycles (7.5 h) + 15 min means bed at 22:45; 6 cycles means 21:15', () => {
  const r = run({});
  assert.equal(r.items[0].value, '22:45 (10:45 pm) for 5 cycles (7 h 30 min of sleep)');
  assert.equal(r.items[1].value, '21:15 (9:15 pm) (6 cycles)');
  assert.equal(r.items[3].value, '00:15 (12:15 am) (6 h), 01:45 (1:45 am) (4 h 30 min)');
  assert.deepEqual(r.table.rows[0], [6, '9 h', '21:15 (9:15 pm)', '21:30 (9:30 pm)', '06:30 (6:30 am)', 'Yes']);
});

test('bed at 23:00: asleep 23:15, wake 06:45 after 5 cycles or 08:15 after 6', () => {
  const r = run({ mode: 'bed', time: '23:00' });
  assert.equal(r.items[0].value, '06:45 (6:45 am) for 5 cycles (7 h 30 min of sleep)');
  assert.equal(r.items[1].value, '08:15 (8:15 am) (6 cycles)');
  assert.equal(r.items[2].value, '23:15 (11:15 pm)');
  assert.equal(r.table.rows[3][4], '03:45 (3:45 am)');
});

test('other cycle lengths and no latency: 100-minute cycles from 22:00 give 4 x 100 = 6 h 40 min (short) and 5 x 100 = 8 h 20 min', () => {
  const r = run({ mode: 'bed', time: '22:00', latency: '0', cycle: '100' });
  assert.deepEqual(r.table.rows.map(x => x[5]), ['No', 'Yes', 'No', 'No']); // 10 h, 8 h 20, 6 h 40, 5 h
  assert.equal(r.items[0].value, '06:20 (6:20 am) for 5 cycles (8 h 20 min of sleep)');
});

test('12-hour input and clock display around midnight and noon', () => {
  assert.equal(parseTime('6:30 am'), 390);
  assert.equal(parseTime('12 am'), 0);
  assert.equal(parseTime('12:30 pm'), 750);
  assert.equal(clock(-15), '23:45 (11:45 pm)');
  assert.equal(clock(720), '12:00 (12:00 pm)');
});

test('refuses unreadable times and out-of-range settings', () => {
  assert.throws(() => run({ time: '' }), /like 06:30/);
  assert.throws(() => run({ time: '25:00' }), /at most 23/);
  assert.throws(() => run({ time: '13 pm' }), /not a real time/);
  assert.throws(() => run({ latency: '-5' }), /at least 0/);
  assert.throws(() => run({ cycle: '30' }), /at least 60/);
  assert.throws(() => run({ mode: 'nap' }), /Choose whether/);
});
