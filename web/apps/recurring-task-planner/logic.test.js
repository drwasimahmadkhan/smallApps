const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { spec, occurrences } = require('./logic.js');
const d = s => L.parseDate(s);
const days = list => list.map(L.formatDate);

test('January 2026 by hand: plants every 2 days = 16, gym Mondays = 4, rent on the 31st = 1', () => {
  const r = spec.compute({ from: '2026-01-01', days: '31', showAll: false, tasks: [
    { name: 'Plants', repeat: 'daily', every: '2', first: '2026-01-01' },
    { name: 'Gym', repeat: 'weekly', every: '1', first: '2026-01-05' },
    { name: 'Rent', repeat: 'monthly', every: '1', first: '2025-12-31' }] });
  assert.equal(r.items[0].value, '2026-01-01 to 2026-01-31 (31 day(s))');
  assert.equal(r.items[1].value, '21');
  // Two tasks on the 5th and 19th (odd days with gym) and the 31st (plants and rent).
  assert.equal(r.items[3].value, '2026-01-05: 2 task(s) (and 2 other day(s) with 2)');
  assert.deepEqual(r.table.rows.find(x => x[0] === '2026-01-31'), ['2026-01-31', 'Saturday', 'Plants, Rent']);
  assert.match(r.text, /Plants \(every 2 days\): 16 time\(s\)/);
  assert.match(r.text, /Gym \(every week\): 4 time\(s\), next Monday, 5 January 2026/);
});

test('monthly on the 31st clamps to month end without drifting', () => {
  const t = { repeat: 'monthly', every: 1, first: d('2026-01-31') };
  assert.deepEqual(days(occurrences(t, d('2026-01-01'), d('2026-05-31'))), ['2026-01-31', '2026-02-28', '2026-03-31', '2026-04-30', '2026-05-31']);
  // Leap year: 2028-02-29
  assert.deepEqual(days(occurrences(t, d('2028-02-01'), d('2028-02-29'))), ['2028-02-29']);
  // Every 3 months from 20 Dec 2026: 20 Mar, 20 Jun 2027
  assert.deepEqual(days(occurrences({ repeat: 'monthly', every: 3, first: d('2026-12-20') }, d('2027-01-01'), d('2027-06-30'))), ['2027-03-20', '2027-06-20']);
});

test('a first date long before the window still lands on the right days', () => {
  // Every 2 weeks from Mon 2024-01-01: 2026-01-12 is 742 days later = 53 fortnights.
  assert.deepEqual(days(occurrences({ repeat: 'weekly', every: 2, first: d('2024-01-01') }, d('2026-01-06'), d('2026-01-31'))), ['2026-01-12', '2026-01-26']);
  // A task that starts after the window has no dates in it.
  assert.deepEqual(occurrences({ repeat: 'daily', every: 1, first: d('2026-03-01') }, d('2026-01-01'), d('2026-01-31')), []);
});

test('show-all lists empty days with a dash', () => {
  const r = spec.compute({ from: '2026-01-01', days: '3', showAll: true, tasks: [{ name: 'Bins', repeat: 'weekly', every: '1', first: '2026-01-02' }] });
  assert.deepEqual(r.table.rows.map(x => x[2]), ['-', 'Bins', '-']);
});

test('bad input is refused with a friendly message', () => {
  const t = { name: 'X', repeat: 'daily', every: '1', first: '2026-01-01' };
  assert.throws(() => spec.compute({ from: '2026-01-01', days: '400', tasks: [t] }), /at most 366/);
  assert.throws(() => spec.compute({ from: '2026-01-01', days: '0', tasks: [t] }), /at least 1/);
  assert.throws(() => spec.compute({ from: '2026-01-01', days: '10', tasks: [Object.assign({}, t, { every: '1.5' })] }), /whole number/);
  assert.throws(() => spec.compute({ from: '2026-01-01', days: '10', tasks: [Object.assign({}, t, { repeat: 'constructor' })] }), /daily, weekly or monthly/);
  assert.throws(() => spec.compute({ from: '2026-01-01', days: '10', tasks: [Object.assign({}, t, { first: '' })] }), /first date/);
  assert.throws(() => spec.compute({ from: '2026-13-01', days: '10', tasks: [t] }), /valid date|not a real/);
  assert.throws(() => spec.compute({ from: '2026-01-01', days: '10', tasks: [Object.assign({}, t, { first: '1850-01-01' })] }), /1900 and 2200/);
  assert.throws(() => spec.compute({ from: '2026-01-01', days: '10', tasks: [] }), /at least one task/);
});
