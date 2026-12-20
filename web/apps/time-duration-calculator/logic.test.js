const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ startTime: '09:15', endTime: '17:45', breakMin: '30', startDate: '', endDate: '' }, o));

test('09:15 to 17:45 is 8 h 30 min; minus a 30-minute break = 8 h = 8.00 h = 480 min', () => {
  const r = run({});
  assert.equal(r.items[0].value, '8 h 0 min');
  assert.equal(r.items[1].value, '8 h 30 min');
  assert.equal(r.items[2].value, '8.00 h');
  assert.equal(r.items[3].value, '480 min');
  assert.equal(r.items[4].value, '28,800 s');
});
test('overnight: 10 pm to 6:30 am is 8 h 30 min; seconds and am/pm forms are read', () => {
  const r = run({ startTime: '10 pm', endTime: '6:30 am', breakMin: '' });
  assert.equal(r.items[0].value, '8 h 30 min');
  assert.match(r.note, /next day/);
  const s = run({ startTime: '10:00:15', endTime: '10:45:00', breakMin: '0' });
  assert.equal(s.items[0].value, '44 min 45 s');
  assert.equal(s.items[1].value, '0.75 h'); // 2685 s / 3600 = 0.746
  assert.equal(app.parseTime('12:30 am', 'x'), 30 * 60);
  assert.equal(app.parseTime('12 pm', 'x'), 12 * 3600);
});
test('with dates: 17 Dec 09:00 to 19 Dec 17:30 is 2 days 8 h 30 min = 56.5 h', () => {
  const r = run({ startTime: '09:00', endTime: '17:30', breakMin: '', startDate: '2026-12-17', endDate: '2026-12-19' });
  assert.equal(r.items[0].value, '2 days 8 h 30 min');
  assert.equal(r.items[1].value, '56.50 h');
  const leap = run({ startTime: '00:00', endTime: '00:00', breakMin: '', startDate: '2024-02-28', endDate: '2024-03-01' });
  assert.equal(leap.items[0].value, '2 days 0 h 0 min'); // 2024 is a leap year: 28 Feb, 29 Feb
});
test('same start and end is zero, not 24 hours', () => {
  assert.equal(run({ startTime: '08:00', endTime: '08:00', breakMin: '' }).items[0].value, '0 min');
  assert.equal(run({ startTime: '08:00', endTime: '24:00', breakMin: '' }).items[0].value, '16 h 0 min');
});
test('refuses bad input with friendly messages', () => {
  assert.throws(() => run({ startTime: '9.15' }), /like 09:15/);
  assert.throws(() => run({ endTime: '17:75' }), /not a real time/);
  assert.throws(() => run({ endTime: '13 pm' }), /not a real time/);
  assert.throws(() => run({ breakMin: 'half hour' }), /valid number for Break/);
  assert.throws(() => run({ breakMin: '600' }), /break is longer/);
  assert.throws(() => run({ startDate: '2026-12-17' }), /Give both dates/);
  assert.throws(() => run({ startDate: '2026-12-18', endDate: '2026-12-17' }), /end is before the start/);
  assert.throws(() => run({ startTime: '' }), /Enter the start time/);
});
