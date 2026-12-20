const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseClock } = require('./logic.js');
const D = (day, start, end, brk) => ({ day, start, end, break: brk });
const run = (days, o) => spec.compute(Object.assign({ days, rate: '', limit: '40', ot: '1.5' }, o));

test('three days by hand: 8:00 + 7:45 + night shift 8:00 = 23:45 (23.75 h)', () => {
  const r = run([D('Mon', '09:00', '17:30', '30'), D('Tue', '08:45', '17:15', '45'), D('Wed', '22:00', '06:00', '')]);
  assert.equal(r.items[0].value, '23:45 (23.75 h)');
  assert.equal(r.items[2].value, '0:00 (0.00 h)');
  assert.deepEqual(r.table.rows[1], ['Tue', '08:45', '17:15', '45 min', '7:45', '7.75']);
  assert.deepEqual(r.table.rows[2], ['Wed', '22:00', '06:00 (+1 day)', '0 min', '8:00', '8.00']);
  assert.equal(r.items[3].value, '3, average 7:55 a day'); // 1425 / 3 = 475 min
});

test('defaults: 8 + 7.75 + 8 + 7.5 + 4 = 35.25 hours', () => {
  const r = spec.compute({ days: spec.inputs[0].value, rate: '', limit: '40', ot: '1.5' });
  assert.equal(r.items[0].value, '35:15 (35.25 h)');
  assert.equal(r.table.rows.length, 5); // the blank Saturday is skipped
});

test('pay with overtime: 45 h at Rs 1,000 with 40 h limit and 1.5x = 40,000 + 7,500', () => {
  const week = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri'].map(d => D(d, '08:00', '17:30', '30')); // 9 h x 5
  const r = run(week, { rate: '1,000' });
  assert.equal(r.items[0].value, '45:00 (45.00 h)');
  assert.equal(r.items[1].value, '40:00 (40.00 h)');
  assert.equal(r.items[2].value, '5:00 (5.00 h)');
  assert.equal(r.items[4].value, '47,500.00');
  assert.equal(r.items[5].value, '7,500.00');
});

test('12-hour times: 12 am is midnight, 12 pm is noon, 5:30 p.m. is 17:30', () => {
  assert.equal(parseClock('12 am', 'x'), 0);
  assert.equal(parseClock('12:15 pm', 'x'), 735);
  assert.equal(parseClock('5:30 p.m.', 'x'), 1050);
  assert.equal(parseClock('7:05', 'x'), 425);
});

test('refuses bad times, breaks longer than the shift and bad rates', () => {
  assert.throws(() => run([D('Mon', '9', '17:00', '')]), /Mon start: enter a time/);
  assert.throws(() => run([D('Mon', '09:00', '25:00', '')]), /at most 23/);
  assert.throws(() => run([D('Mon', '13 pm', '17:00', '')]), /not a real time/);
  assert.throws(() => run([D('Mon', '09:00', '10:00', '60')]), /break \(60 min\) is as long as the shift/);
  assert.throws(() => run([D('Mon', '09:00', '17:00', 'half')]), /whole minutes/);
  assert.throws(() => run([D('Mon', '09:00', '17:00', '')], { rate: 'abc' }), /plain number for Hourly rate/);
  assert.throws(() => run([]), /at least one day/);
  assert.throws(() => run([D('Mon', '09:00', '17:00', '')], { ot: '0.5' }), /at least 1/);
});
