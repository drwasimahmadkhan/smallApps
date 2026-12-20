const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, progress, status } = require('./logic.js');
const krs = [
  { objective: 'Get fit', kr: '5 km run time (minutes)', start: '35', target: '28', current: '31', weight: '1' },
  { objective: '', kr: 'Workouts done', start: '0', target: '48', current: '36', weight: '1' },
  { objective: 'Build savings', kr: 'Emergency fund (Rs)', start: '0', target: '300,000', current: '120,000', weight: '1' }];
const base = { krs, from: '2026-10-01', to: '2026-12-31', today: '2026-12-17' };

test('defaults by hand on 17 Dec: run 4/7 = 57%, workouts 36/48 = 75%, fund 40%; overall (66.07 + 40) / 2 = 53%', () => {
  const r = spec.compute(base);
  assert.equal(r.items[0].value, '53% (score 0.5 of 1.0)');
  // 1 Oct to 17 Dec is day 78 of the 92-day period; 14 days remain.
  assert.equal(r.items[1].value, '85% (day 78 of 92, 14 days left)');
  assert.equal(r.items[2].value, '0 of 3');
  assert.equal(r.items[3].value, '66% (score 0.7)');
  assert.equal(r.items[4].value, '40% (score 0.4)');
  assert.deepEqual(r.table.rows.map(x => x[2]), ['57%', '75%', '40%']);
  assert.deepEqual(r.table.rows.map(x => x[3]), ['Behind', 'A bit behind', 'Behind']);
  // still needed in 2 weeks: run 3 minutes faster, 12 workouts, Rs 180,000
  assert.deepEqual(r.table.rows.map(x => x[4]), ['-1.5', '6', '90,000']);
});

test('falling targets and overshoot: progress works both ways and scores cap at 100%', () => {
  assert.equal(progress(50000, 30000, 40000), 0.5);
  assert.equal(progress(0, 10, 12), 1.2);
  const r = spec.compute(Object.assign({}, base, { krs: [
    { objective: 'Spend less', kr: 'Monthly spend', start: '50000', target: '30000', current: '55000' },
    { objective: '', kr: 'Books read', start: '0', target: '10', current: '12' }] }));
  assert.equal(r.table.rows[0][2], '-25% (moved away from target)');
  assert.equal(r.table.rows[1][2], '120% (beyond target)');
  assert.equal(r.table.rows[1][3], 'Done');
  assert.equal(r.items[3].value, '50% (score 0.5)'); // (0 + 1) / 2, blank weight counts as 1
});

test('weights and the calendar: weight 3 vs 1, before the period and after it ends', () => {
  const two = [{ objective: 'O', kr: 'A', start: '0', target: '100', current: '100', weight: '3' }, { objective: '', kr: 'B', start: '0', target: '100', current: '0', weight: '1' }];
  assert.equal(spec.compute(Object.assign({}, base, { krs: two })).items[0].value, '75% (score 0.8 of 1.0)');
  const early = spec.compute(Object.assign({}, base, { today: '2026-09-20' }));
  assert.equal(early.items[1].value, '0% (day 0 of 92, 92 days left)');
  assert.equal(early.table.rows[0][3], 'Period not started');
  const late = spec.compute(Object.assign({}, base, { today: '2027-01-05' }));
  assert.equal(late.items[1].value, '100% (day 92 of 92, 0 days left)');
  assert.equal(late.table.rows[2][4], 'Period over');
  assert.equal(status(0.85, 0.85), 'On track');
});

test('refuses bad rows with a clear message', () => {
  const one = r => Object.assign({}, base, { krs: [Object.assign({ objective: 'O', kr: 'K', start: '0', target: '10', current: '5' }, r)] });
  assert.throws(() => spec.compute(one({ target: '0' })), /target must differ from the start/);
  assert.throws(() => spec.compute(one({ current: 'half' })), /valid number for Row 1 current value/);
  assert.throws(() => spec.compute(one({ objective: '' })), /type the objective/);
  assert.throws(() => spec.compute(one({ weight: '0' })), /at least 0.01/);
  assert.throws(() => spec.compute(Object.assign({}, base, { krs: [] })), /at least one key result/);
  assert.throws(() => spec.compute(Object.assign({}, base, { to: '2026-09-01' })), /end on or after/);
  assert.throws(() => spec.compute(Object.assign({}, base, { today: '2026-02-30' })), /not a real calendar date/);
});
