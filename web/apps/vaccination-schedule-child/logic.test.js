const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, VISITS, dueDate } = require('./logic.js');
const L = require('../../shared/lib.js');
const base = { name: '', dob: '2026-01-10', today: '2026-03-25', done: 'w6' };
const run = o => spec.compute(Object.assign({}, base, o));

test('due dates by hand from Saturday 10 Jan 2026: +42, +70, +98 days, +9 and +15 months', () => {
  const r = run({});
  assert.deepEqual(r.table.rows.map(x => x.slice(0, 3)), [
    ['At birth', '2026-01-10', 'Saturday'], ['6 weeks', '2026-02-21', 'Saturday'], ['10 weeks', '2026-03-21', 'Saturday'],
    ['14 weeks', '2026-04-18', 'Saturday'], ['9 months', '2026-10-10', 'Saturday'], ['15 months', '2027-04-10', 'Saturday']]);
  assert.equal(r.table.rows[3][3], 'OPV-3, Pentavalent-3, PCV-3, IPV-1 (polio injection)');
});

test('status on 25 Mar 2026 with birth and 6-week visits done', () => {
  const r = run({ name: 'Ayan' });
  assert.equal(r.items[0].label, "Ayan's visit");
  assert.equal(r.items[0].value, '10 weeks visit was due on Saturday, 21 March 2026 (4 days ago): go as soon as you can');
  assert.equal(r.items[1].value, '10 weeks 4 days'); // 21 + 28 + 25 = 74 days
  assert.equal(r.items[2].value, 'OPV-2, Pentavalent-2, PCV-2, Rota-2');
  assert.equal(r.items[3].value, 'none'); // 4 days is within the 2-week "due now" window
  assert.equal(r.items[4].value, '7 of 19 doses (2 of 6 visits)');
  assert.deepEqual(r.table.rows.map(x => x[4]), ['Done', 'Done', 'Due now', 'Upcoming', 'Upcoming', 'Upcoming']);
});

test('late visits, the next visit in the future, and month-end birthdays', () => {
  const late = run({ today: '2026-04-10', done: 'birth' });
  assert.equal(late.items[3].value, '6 weeks, 10 weeks');
  assert.equal(run({ today: '2026-04-10', done: 'w10' }).items[0].value, '14 weeks visit on Saturday, 18 April 2026 (in 8 days)');
  assert.equal(run({ today: '2026-04-18', done: 'w10' }).items[0].value, '14 weeks visit is due today, Saturday, 18 April 2026');
  assert.equal(run({ today: '2027-05-01', done: 'm15' }).items[0].value, 'All routine EPI visits are done.');
  const d = L.parseDate('2025-11-30');
  assert.equal(L.formatDate(dueDate(d, VISITS[5])), '2027-02-28'); // 30 Nov + 15 months -> end of February
  assert.equal(run({ dob: '2025-01-31', today: '2026-04-30', done: 'm9' }).items[1].value, '15 months 0 days');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ dob: '' }), /valid date for date of birth/);
  assert.throws(() => run({ dob: '2026-02-29' }), /not a real calendar date/);
  assert.throws(() => run({ dob: '2026-04-01' }), /after today/);
  assert.throws(() => run({ dob: '2020-01-01' }), /children under 5/);
  assert.throws(() => run({ done: 'w12' }), /Choose a valid option for visits done/);
});
