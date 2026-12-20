const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = () => ({ from: 'Asia/Karachi', to: 'Europe/London', date: '2027-01-20', bed: '23:00', wake: '07:00', days: '3', step: '60' });

test('defaults by hand: Karachi UTC+5 to London UTC+0 in January is 5 h west; 3 nights of 1 h later', () => {
  const r = app.spec.compute(base());
  assert.equal(r.items[0].value, 'UK (London) is 5 h behind Pakistan (Karachi, Lahore) on 2027-01-20');
  assert.deepEqual(r.table.rows, [
    ['2027-01-17', 'later by 1 h', '00:00 (after midnight)', '08:00'],
    ['2027-01-18', 'later by 2 h', '01:00 (after midnight)', '09:00'],
    ['2027-01-19', 'later by 3 h', '02:00 (after midnight)', '10:00']]);
  assert.equal(r.items[2].value, '3 h of 5 h');
  // 2 h left at 1.5 h a day westward -> 2 days; 02:00 Karachi = 21:00 London
  assert.equal(r.items[3].value, '2 h, about 2 days');
  assert.equal(r.items[4].value, '21:00 UK time (aim for 23:00)');
});

test('daylight saving: London is only 4 h behind in July; New York 10 h before and 9 h after 14 March 2027', () => {
  assert.match(app.spec.compute(Object.assign(base(), { date: '2027-07-01' })).items[0].value, /is 4 h behind/);
  const before = app.spec.compute(Object.assign(base(), { to: 'America/New_York', date: '2027-03-10' }));
  assert.match(before.items[0].value, /is 10 h behind/);
  assert.equal(before.items[6].label, 'Long shift');
  const after = app.spec.compute(Object.assign(base(), { to: 'America/New_York', date: '2027-03-20' }));
  assert.match(after.items[0].value, /is 9 h behind/);
  assert.equal(after.items.length, 6);
});

test('eastward to Tokyo (+4 h) moves sleep earlier; Nepal (+45 min) never shifts past the difference', () => {
  const r = app.spec.compute(Object.assign(base(), { to: 'Asia/Tokyo', days: '2' }));
  assert.deepEqual(r.table.rows.map(x => [x[0], x[2], x[3]]), [['2027-01-18', '22:00', '06:00'], ['2027-01-19', '21:00', '05:00']]);
  assert.equal(r.items[3].value, '2 h, about 2 days');
  assert.equal(r.items[4].value, '01:00 Japan time (aim for 23:00)'); // 21:00 Karachi = 01:00 Tokyo
  const n = app.spec.compute(Object.assign(base(), { to: 'Asia/Kathmandu', days: '2' }));
  assert.deepEqual(n.table.rows.map(x => x[1]), ['earlier by 45 min', 'earlier by 45 min']);
  assert.equal(n.items[3].value, 'nothing, you will already be on local time');
  assert.equal(app.spec.compute(Object.assign(base(), { to: 'Asia/Karachi' })).items[1].value, 'none');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => app.spec.compute(Object.assign(base(), { bed: '11pm' })), /24-hour time/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { wake: '24:30' })), /real time/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { bed: '23:00', wake: '01:00' })), /2 h of sleep/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { days: '8' })), /at most 7/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { step: '0' })), /at least 15/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { step: 'abc' })), /valid number/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { to: 'Mars/Base' })), /fly to in the list/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { date: '2027-13-01' })), /Departure date/);
});
