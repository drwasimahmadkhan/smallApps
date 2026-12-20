const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { spec, parseJournal, streaks } = require('./logic.js');
const J = '2026-12-15\nOffice was busy. Finished the report.\n\n2026-12-16\nRain in Lahore. Chai with Faisal.\n2026-12-17 Thursday\nStarted the journal app.\n';
const base = { journal: J, search: '', day: '', today: '2026-12-17' };
const run = o => spec.compute(Object.assign({}, base, o));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('three days written, counted by hand: 6 + 6 + 4 = 16 words, streak 3', () => {
  const r = run({});
  assert.equal(item(r, 'Today'), 'Written: 4 words');
  assert.equal(item(r, 'Writing streak'), '3 days (longest 3)');
  assert.equal(item(r, 'Entries in December'), '3 of 17 days so far');
  assert.equal(item(r, 'All entries'), '3 days, 16 words (about 5 a day)');
  assert.deepEqual(r.table.rows, [['2026-12-17', 'Thu', 4, 'Thursday'], ['2026-12-16', 'Wed', 6, 'Rain in Lahore. Chai with Faisal.'], ['2026-12-15', 'Tue', 6, 'Office was busy. Finished the report.']]);
});

test('streak continues from yesterday until today is written; longest run is kept', () => {
  assert.equal(item(run({ today: '2026-12-18' }), 'Writing streak'), '3 days (longest 3)');
  assert.equal(item(run({ today: '2026-12-18' }), 'Today'), 'Not written yet');
  assert.equal(item(run({ today: '2026-12-19' }), 'Writing streak'), '0 days (longest 3)');
  const e = parseJournal('2026-12-01\na\n2026-12-02\nb\n2026-12-05\nc\n2026-12-06\n', L.parseDate('2026-12-06'));
  assert.deepEqual(streaks(e, L.parseDate('2026-12-06')), { current: 1, longest: 2 }); // 6 Dec has no words yet
});

test('search, one day to copy, and a date written twice is joined', () => {
  assert.equal(item(run({ search: 'chai' }), 'Entries matching the search'), '1 of 3');
  assert.equal(run({ day: '2026-12-16' }).text, '2026-12-16\nRain in Lahore. Chai with Faisal.');
  assert.equal(run({ day: '2026-12-01' }).text, 'No entry for 2026-12-01.');
  const r = run({ journal: J + '2026-12-15\nAlso paid the bill.' });
  assert.equal(item(r, 'Dates written twice (joined)'), '2026-12-15');
  assert.match(r.text, /^2026-12-15\nOffice was busy\. Finished the report\.\n\nAlso paid the bill\./);
  assert.equal(item(run({ journal: '2026-12-17\n' }), 'All entries'), 'None yet');
});

test('a body line that starts with a short date and more words is just text', () => {
  const e = parseJournal('2026-12-10\n2024-5-10 was our wedding day', L.parseDate('2026-12-17'));
  assert.equal(e.length, 1);
  assert.equal(e[0].words, 5);
});

test('refuses text before the first date, bad and future dates, with a friendly message', () => {
  assert.throws(() => run({ journal: 'Dear diary\n2026-12-17\nHi' }), /Line 1: start the journal with a date line like 2026-12-17/);
  assert.throws(() => run({ journal: '2026-02-30\nHi' }), /not a real calendar date/);
  assert.throws(() => run({ journal: '2026-12-25\nEid?' }), /Line 1: 2026-12-25 is after today/);
  assert.throws(() => run({ journal: '2026-12-5\nHi' }), /YYYY-MM-DD/);
  assert.throws(() => run({ day: 'yesterday' }), /valid date for the day to show/);
});
