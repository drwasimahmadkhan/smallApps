const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const conv = (date, time, from, to) => app.spec.compute({ date, time, from, to });

test('Karachi (UTC+5) 09:00 on 20 Jan 2027: London 04:00 (UTC+0), New York 23:00 the day before (UTC-5)', () => {
  const r = conv('2027-01-20', '09:00', 'Asia/Karachi', 'Europe/London');
  assert.equal(r.items[0].value, '04:00, Wednesday, 20 January 2027');
  assert.equal(r.items[2].value, 'UK is 5 h behind');
  assert.equal(r.items[3].value, '04:00, Wednesday, 20 January 2027 (offsets: UTC+05:00 → UTC+00:00)');
  assert.equal(conv('2027-01-20', '9 am', 'Asia/Karachi', 'America/New_York').items[0].value, '23:00, Tuesday, 19 January 2027 (day before)');
});

test('summer time and odd offsets: London is UTC+1 in July; India +5:30 and Nepal +5:45; Auckland New Year morning is midnight in Karachi', () => {
  assert.equal(conv('2027-07-01', '09:00', 'Asia/Karachi', 'Europe/London').items[0].value, '05:00, Thursday, 1 July 2027');
  assert.equal(conv('2027-07-01', '09:00', 'Asia/Karachi', 'Asia/Kolkata').items[2].value, 'India is 30 min ahead');
  assert.match(conv('2027-07-01', '09:00', 'Asia/Karachi', 'Asia/Kathmandu').items[0].value, /^09:45/);
  assert.equal(conv('2027-07-01', '09:00', 'Asia/Karachi', 'America/St_Johns').items[2].value, 'Canada is 7 h 30 min behind'); // UTC-2:30 in summer
  // 08:00 NZDT (UTC+13) = 19:00 UTC on 31 Dec = 00:00 on 1 Jan in Pakistan
  const r = conv('2027-01-01', '08:00', 'Pacific/Auckland', 'Asia/Karachi');
  assert.equal(r.items[0].value, '00:00, Friday, 1 January 2027');
  assert.equal(r.items[3].value, '19:00, Thursday, 31 December 2026 (offsets: UTC+13:00 → UTC+05:00)');
});

test('clock changes in New York 2027: 02:30 on 14 March is skipped, 01:30 on 7 November happens twice', () => {
  const gap = conv('2027-03-14', '02:30', 'America/New_York', 'UTC');
  assert.match(gap.items[4].value, /does not exist/);
  assert.equal(gap.items[0].value, '07:30, Sunday, 14 March 2027'); // read with EST (UTC-5)
  const twice = conv('2027-11-07', '01:30', 'America/New_York', 'Asia/Karachi');
  assert.match(twice.items[4].value, /happens twice.*UTC−04:00/);
  assert.equal(twice.items[0].value, '10:30, Sunday, 7 November 2027'); // 01:30 EDT = 05:30 UTC = 10:30 PKT
  assert.equal(conv('2027-01-20', '12 pm', 'UTC', 'UTC').items[2].value, 'same time');
  assert.equal(conv('2027-01-20', '09:00', 'Asia/Karachi', 'Europe/London').table.rows.length, 41);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => conv('2027-01-20', '25:00', 'UTC', 'UTC'), /00 to 23/);
  assert.throws(() => conv('2027-01-20', '9:75', 'UTC', 'UTC'), /00 to 59/);
  assert.throws(() => conv('2027-01-20', '13 pm', 'UTC', 'UTC'), /1 to 12/);
  assert.throws(() => conv('2027-01-20', 'noonish', 'UTC', 'UTC'), /like 14:30/);
  assert.throws(() => conv('2027-01-20', '', 'UTC', 'UTC'), /like 14:30/);
  assert.throws(() => conv('2027-02-29', '10:00', 'UTC', 'UTC'), /real calendar date/);
  assert.throws(() => conv('2027-01-20', '10:00', 'Mars/Olympus', 'UTC'), /convert from in the list/);
  assert.throws(() => conv('2027-01-20', '10:00', 'UTC', 'toString'), /convert to in the list/);
});
