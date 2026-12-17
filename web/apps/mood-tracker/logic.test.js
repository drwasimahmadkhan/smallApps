const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const rows = [{ date: '2026-12-01', mood: '2', tags: 'work' }, { date: '2026-12-02', mood: '3', tags: 'work, slept badly' }, { date: '2026-12-03', mood: '3', tags: '' },
  { date: '2026-12-04', mood: '4', tags: 'friends' }, { date: '2026-12-05', mood: '4', tags: '' }, { date: '2026-12-06', mood: '5', tags: 'exercise, family' },
  { date: '2026-12-07', mood: '4', tags: 'Exercise' }];
const run = o => app.spec.compute(Object.assign({ rows, window: '3', minTag: '1' }, o));

test('a week by hand: average 25/7 = 3.6; last 3 days 4.3 vs 3.3 before', () => {
  const r = run({});
  assert.equal(r.items[0].value, '3.6 of 5 (Good)');
  assert.equal(r.items[1].value, '4.3 vs 3.3 (+1.0)');
  assert.equal(r.items[3].value, '2026-12-06 (5.0): exercise, family');
  assert.equal(r.items[4].value, '2026-12-01 (2.0): work');
});
test('trend: least-squares slope 11/28 per day = +2.75, shown as +2.8 points a week', () => {
  // x = 0..6, mean 3; sum (x-3)y = -6-6-3+0+4+10+12 = 11; sum (x-3)^2 = 28
  assert.equal(app.slope([2, 3, 3, 4, 4, 5, 4].map((y, x) => ({ x, y }))), 11 / 28);
  assert.equal(run({}).items[2].value, '+2.8 points a week (improving)');
});
test('tags are averaged case-insensitively and sorted best first; two entries on one day are averaged', () => {
  const r = run({});
  assert.deepEqual(r.table.rows[0], ['family', 1, '5.0', '+1.4']);
  assert.deepEqual(r.table.rows.find(x => x[0] === 'exercise'), ['exercise', 2, '4.5', '+0.9']);
  assert.deepEqual(r.table.rows.find(x => x[0] === 'work'), ['work', 2, '2.5', '−1.1']);
  const two = run({ rows: [{ date: '2026-12-01', mood: '2' }, { date: '2026-12-01', mood: '5' }], minTag: '2' });
  assert.equal(two.items[0].value, '3.5 of 5 (Good)');
  assert.equal(two.items[5].value, '1 of 1');
  assert.equal(two.table.rows[0][0], 'No tags yet');
});
test('gaps in the log: days logged counts the span; the comparison uses calendar days', () => {
  const r = run({ rows: [{ date: '2026-12-01', mood: '1' }, { date: '2026-12-10', mood: '5' }] });
  assert.equal(r.items[5].value, '2 of 10');
  assert.equal(r.items[1].value, '5.0 (no earlier days to compare)');
  assert.equal(r.items[2].value, 'not enough days yet');
});
test('refuses bad input with friendly messages', () => {
  assert.throws(() => run({ rows: [{ date: '2026-12-01', mood: 'happy' }] }), /valid number for the mood on row 1/);
  assert.throws(() => run({ rows: [{ date: '2026-12-01', mood: '7' }] }), /at most 5/);
  assert.throws(() => run({ rows: [{ date: '2026-13-01', mood: '3' }] }), /not a real calendar date/);
  assert.throws(() => run({ window: '0' }), /at least 1/);
  assert.throws(() => run({ rows: [] }), /at least one day/);
});
