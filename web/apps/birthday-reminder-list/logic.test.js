const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { spec, readBirthday, next } = require('./logic.js');
const people = JSON.parse(JSON.stringify(spec.inputs[0].value));
const run = v => spec.compute(Object.assign({ people, today: '2026-12-17', within: '365', remind: '7', leap: 'feb28' }, v));

test('sorted by next birthday with ages worked out by hand (today 17 Dec 2026)', () => {
  const r = run({});
  assert.deepEqual(r.table.rows, [
    ['Bilal', '2026-12-17', 'Thursday', 'today', '41', '—'],
    ['Ali', '2026-12-25', 'Friday', '8 days', '36', '2026-12-18'],
    ['Zain', '2027-01-05', 'Tuesday', '19 days', '2', '2026-12-29'],
    ['Sara', '2027-02-28', 'Sunday', '73 days', '27', '2027-02-21'],   // 14 + 31 + 28 days
    ['Ammi', '2027-03-08', 'Monday', '81 days', '—', '2027-03-01']
  ]);
  assert.equal(r.items[0].value, 'Bilal today, turns 41');
  assert.equal(r.items[1].value, 'Bilal (41)');
});

test('29 February birthdays move to 1 March when chosen, and stay on 29 Feb in leap years', () => {
  const r = run({ leap: 'mar1' });
  assert.deepEqual(r.table.rows[3].slice(0, 4), ['Sara', '2027-03-01', 'Monday', '74 days']);
  const b = readBirthday('2000-02-29', 'x');
  assert.equal(L.formatDate(next(b, L.parseDate('2027-12-01'), 'feb28').date), '2028-02-29');
});

test('the window and reminders: next 10 days shows two people; a 10-day reminder flags Ali now', () => {
  const r = run({ within: '10', remind: '10' });
  assert.equal(r.table.rows.length, 2);
  assert.equal(r.items[2].value, '2 birthdays');
  assert.equal(r.items[3].value, 'Ali');
  assert.equal(r.table.rows[1][5], 'now');
  assert.match(r.note, /3 more birthdays come later/);
});

test('a birthday on 1 January seen from 31 December, and a baby born today', () => {
  const r = run({ people: [{ name: 'Hina', born: '1999-01-01' }, { name: 'Baby', born: '2026-12-31' }], today: '2026-12-31' });
  assert.deepEqual(r.table.rows[0], ['Baby', '2026-12-31', 'Thursday', 'today', '0', '—']);
  assert.deepEqual(r.table.rows[1].slice(0, 5), ['Hina', '2027-01-01', 'Friday', '1 day', '28']);
  assert.equal(r.items[0].value, 'Baby today (born today)');
});

test('refuses unreadable, impossible and future birthdays with a friendly message', () => {
  assert.throws(() => run({ people: [{ name: 'Ali', born: '25/12/1990' }] }), /YYYY-MM-DD, or MM-DD/);
  assert.throws(() => run({ people: [{ name: 'Ali', born: '1990-02-30' }] }), /not a real calendar date/);
  assert.throws(() => run({ people: [{ name: 'Ali', born: '13-01' }] }), /not a real calendar date/);
  assert.throws(() => run({ people: [{ name: 'Ali', born: '2030-01-01' }] }), /after today/);
  assert.throws(() => run({ people: [{ name: 'Ali', born: '' }] }), /Enter a birthday for Ali/);
  assert.throws(() => run({ people: [] }), /at least one name/);
  assert.throws(() => run({ within: '400' }), /at most 366/);
});
