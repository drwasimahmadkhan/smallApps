const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ iftar: '18:00', bed: '23:00', wake: '03:30', end: '04:30', target: '2.5', glass: '250' }, o));

test('2.5 L in 250 ml glasses = 10: 1 at iftar, 7 from 18:30 to 22:30 every 40 min, 2 at sehri', () => {
  const r = run({});
  assert.equal(r.items[0].value, '10 × 250 ml = 2.50 L');
  assert.equal(r.items[1].value, '1 at iftar, 7 in the evening, 2 at sehri');
  assert.deepEqual(r.table.rows.map(x => x[0]), ['18:00', '18:30', '19:10', '19:50', '20:30', '21:10', '21:50', '22:30', '03:30', '04:20']);
  assert.equal(r.items[2].value, 'about every 40 minutes');
  assert.equal(r.items[3].value, '13 h 30 min (sehri end to iftar)'); // 04:30 to 18:00
  assert.equal(r.table.rows[9][4], '2.50 L');
});
test('a bedtime after midnight and pm times work; 2 L in 300 ml glasses rounds up to 7 glasses', () => {
  const r = run({ iftar: '7:10 pm', bed: '00:30', wake: '4:00 am', end: '04:50', target: '2', glass: '300' });
  // 2000 / 300 = 6.67 -> 7; sehri floor(7/4) = 1; evening 5 from 19:40 to 00:00, every 65 min
  assert.equal(r.items[1].value, '1 at iftar, 5 in the evening, 1 at sehri');
  assert.deepEqual(r.table.rows.map(x => x[0]), ['19:10', '19:40', '20:45', '21:50', '22:55', '00:00', '04:00']);
});
test('exactly divisible targets do not add an extra glass', () => {
  assert.equal(run({ target: '3', glass: '250' }).items[0].value, '12 × 250 ml = 3.00 L');
  assert.equal(run({ target: '0.5', glass: '250' }).items[1].value, '1 at iftar, 0 in the evening, 1 at sehri');
});
test('refuses unreadable, out-of-order and crowded plans with friendly messages', () => {
  assert.throws(() => run({ target: 'lots' }), /valid number for Water target/);
  assert.throws(() => run({ iftar: '25:00' }), /iftar time like 18:05/);
  assert.throws(() => run({ wake: '22:00' }), /Put the times in order/);
  assert.throws(() => run({ end: '03:40' }), /at least 15 minutes/);
  assert.throws(() => run({ bed: '18:30' }), /at least an hour after iftar/);
  assert.throws(() => run({ target: '4', glass: '200', bed: '20:30' }), /less than 20 minutes apart/);
  assert.throws(() => run({ target: '6', glass: '100' }), /more than 30 glasses/);
});
