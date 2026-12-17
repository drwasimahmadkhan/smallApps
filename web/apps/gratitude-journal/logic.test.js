const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, topWords, readDays } = require('./logic.js');
const L = require('../../shared/lib.js');
const days = [
  { date: '2026-12-17', one: "Ammi's biryani", two: 'Finished the report', three: '' },
  { date: '2026-12-16', one: 'Rain after weeks', two: 'Chai with Faisal', three: 'Kids laughed at dinner' },
  { date: '2026-12-10', one: 'Sunny morning walk', two: 'Got paid on time', three: 'Called Nani' }
];
const base = { days, search: '', today: '2026-12-17' };
const run = o => spec.compute(Object.assign({}, base, o));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('by hand on 17 Dec: 2 of 3 today, streak 2, 8 things on 3 days, 2 full days', () => {
  const r = run({});
  assert.equal(item(r, 'Today'), '2 of 3 written');
  assert.equal(item(r, 'Streak'), '2 days in a row');
  assert.equal(item(r, 'History'), '8 good things on 3 days (2 full days of three)');
  assert.equal(item(r, 'A week ago today'), 'Sunny morning walk; Got paid on time; Called Nani');
  assert.deepEqual(r.table.rows.map(x => x[0]), ['Thu 2026-12-17', 'Wed 2026-12-16', 'Thu 2026-12-10']);
  assert.equal(r.text.split('\n\n')[0], "Thu 2026-12-17\n  1. Ammi's biryani\n  2. Finished the report");
});

test('streak waits for today, then breaks after a missed day; a week ago with nothing', () => {
  assert.equal(item(run({ today: '2026-12-18' }), 'Streak'), '2 days in a row');
  assert.equal(item(run({ today: '2026-12-18' }), 'Today'), '0 of 3 written');
  assert.equal(item(run({ today: '2026-12-19' }), 'Streak'), '0 days in a row');
  assert.equal(item(run({ today: '2026-12-18' }), 'A week ago today'), 'Nothing written that day');
});

test('words that come up on more than one day, and search', () => {
  const more = days.concat([{ date: '2026-12-12', one: 'Chai at the dhaba', two: 'A long walk', three: '' }]);
  assert.equal(item(run({ days: more }), 'Comes up most'), 'chai (2 days), walk (2 days)');
  assert.deepEqual(topWords(readDays([{ date: '2026-12-01', one: 'chai chai chai', two: '', three: '' }], L.parseDate('2026-12-17')), 5), []); // one day only
  assert.equal(item(run({ search: 'FAISAL' }), 'Days matching the search'), '1 of 3');
  assert.match(run({ days: [{ date: '', one: '', two: '', three: '' }] }).items[2].value, /Nothing yet/);
  assert.equal(run({ days: [{ date: '2026-12-17', one: '', two: '', three: '' }] }).items[0].value, '0 of 3 written'); // today's empty row is not an error
});

test('refuses missing dates, repeated days, future days and empty days', () => {
  assert.throws(() => run({ days: [{ date: '', one: 'x', two: '', three: '' }] }), /Row 1: choose the date/);
  assert.throws(() => run({ days: days.concat([{ date: '2026-12-16', one: 'x', two: '', three: '' }]) }), /Row 4: 2026-12-16 is already on row 2/);
  assert.throws(() => run({ days: [{ date: '2026-12-31', one: 'x', two: '', three: '' }] }), /after today/);
  assert.throws(() => run({ today: '2026-13-01' }), /not a real calendar date/);
});
