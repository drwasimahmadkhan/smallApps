const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, monthGrid } = require('./logic.js');
const base = { month: '2026-12', weekStart: '1', notes: [], today: '2026-12-17' };
const run = o => spec.compute(Object.assign({}, base, o));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;
const notes = [
  { date: '2026-12-16', note: 'Ammi doctor 4 pm' },
  { date: '2026-12-25', note: 'Quaid Day holiday' },
  { date: '2026-12-25', note: 'Collect cake' },
  { date: '2027-01-01', note: 'New Year' },
  { date: '', note: '' }
];

test('December 2026 starts on a Tuesday: 5 week rows, Monday first, today in brackets', () => {
  const r = run({});
  assert.equal(item(r, 'December 2026'), '31 days, starts on Tuesday');
  assert.deepEqual(r.table.columns, ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']);
  assert.equal(r.table.rows.length, 5);
  assert.deepEqual(r.table.rows[0], ['', '1', '2', '3', '4', '5', '6']);
  assert.deepEqual(r.table.rows[2], ['14', '15', '16', '[17]', '18', '19', '20']);
  assert.deepEqual(r.table.rows[4], ['28', '29', '30', '31', '', '', '']);
});

test('Sunday-first weeks and February lengths (2026 has 28 days, 2028 has 29)', () => {
  assert.deepEqual(run({ weekStart: '0' }).table.rows[0], ['', '', '1', '2', '3', '4', '5']);
  assert.equal(monthGrid(2026, 1, 0).length, 4); // 1 Feb 2026 is a Sunday: exactly four weeks
  assert.deepEqual(monthGrid(2026, 1, 1)[0], [null, null, null, null, null, null, 1]);
  assert.equal(item(run({ month: '2028-02' }), 'February 2028'), '29 days, starts on Tuesday');
  assert.equal(item(run({ month: '2027-2' }), 'February 2027'), '28 days, starts on Monday');
});

test('notes: a dot per note on its day, the month list and the next note from today', () => {
  const r = run({ notes });
  assert.equal(r.table.rows[2][2], '16 •');
  assert.equal(r.table.rows[3][4], '25 ••');
  assert.equal(item(r, 'Notes this month'), '3 on 2 days');
  assert.equal(item(r, 'Next note from today'), 'Fri 25 Dec 2026: Quaid Day holiday (in 8 days)');
  assert.equal(item(r, 'Notes in other months'), '1');
  assert.equal(r.text, 'Wed 16 Dec: Ammi doctor 4 pm\nFri 25 Dec: Quaid Day holiday\nFri 25 Dec: Collect cake');
  assert.equal(item(run({ notes, today: '2026-12-16' }), 'Next note from today'), 'Wed 16 Dec 2026: Ammi doctor 4 pm (today)');
  assert.equal(item(run({ notes, today: '2027-01-02' }), 'Next note from today'), 'Nothing coming up');
});

test('refuses a bad month, a note with no day and an impossible date', () => {
  assert.throws(() => run({ month: 'December' }), /YYYY-MM/);
  assert.throws(() => run({ month: '2026-13' }), /YYYY-MM/);
  assert.throws(() => run({ month: '1800-01' }), /between the years 1900 and 2200/);
  assert.throws(() => run({ notes: [{ date: '', note: 'Something' }] }), /Note 1: choose the day/);
  assert.throws(() => run({ notes: [{ date: '2026-02-29', note: 'Leap?' }] }), /not a real calendar date/);
  assert.throws(() => run({ weekStart: '3' }), /valid first day of the week/);
});
