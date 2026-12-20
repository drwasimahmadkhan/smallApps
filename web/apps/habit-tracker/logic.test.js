const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = today => Object.assign(Object.fromEntries(app.spec.inputs.map(i => [i.id, typeof i.value === 'function' ? '' : JSON.parse(JSON.stringify(i.value))])), { today });

test('defaults on Sunday 6 Dec 2026 by hand: Walk done 1-4 Dec (best 4, streak 0), Read 1, 2, 4, 6 (streak 1, best 2), No sugar 2-4 (best 3)', () => {
  const r = app.spec.compute(base('2026-12-06'));
  assert.equal(r.items[0].value, '1 of 3 habits done (2026-12-06)');
  assert.equal(r.items[1].value, 'streak 0 days · best 4 · December 2026: 4 of 6 days');
  assert.equal(r.items[2].value, 'streak 1 day · best 2 · December 2026: 4 of 6 days');
  assert.equal(r.items[3].value, 'streak 0 days · best 3 · December 2026: 3 of 6 days');
  // 1 December 2026 is a Tuesday, so the first week starts with an empty Monday
  assert.deepEqual(r.table.rows[0], ['', '1 ✓✓·', '2 ✓✓✓', '3 ✓·✓', '4 ✓✓✓', '5 ···', '6 ·✓·']);
  assert.deepEqual(r.table.rows[4], ['28', '29', '30', '31', '', '', '']);
  assert.match(r.text, /Read 10 pages    ✓✓·✓·✓\n/);
  assert.deepEqual(r.bars.map(b => b.value), [67, 67, 50]); // 4/6, 4/6, 3/6
});

test('a streak survives until today ends: on 5 Dec Walk shows 4 days, not done today yet', () => {
  const r = app.spec.compute(base('2026-12-05'));
  assert.equal(r.items[1].value, 'streak 4 days (not done today yet) · best 4 · December 2026: 4 of 5 days');
  assert.equal(r.items[0].value, '0 of 3 habits done (2026-12-05)');
  assert.equal(r.items[4].value, '1 logged day after 2026-12-05'); // the 6 Dec line is left out when looking back
});

test('streaks across a month end, other months, prefixes and numbers', () => {
  const v = Object.assign(base('2027-01-02'), { habits: 'Pray Fajr\nRun\nRead', log: [
    { date: '2026-12-30', done: 'pray' }, { date: '2026-12-31', done: '1' }, { date: '2027-01-01', done: 'Pray Fajr, run' }, { date: '2027-01-01', done: 'Read' }, { date: '2027-01-02', done: 'PRAY FAJR' }] });
  const r = app.spec.compute(v);
  assert.equal(r.items[1].value, 'streak 4 days · best 4 · January 2027: 2 of 2 days');
  assert.equal(r.items[2].value, 'streak 1 day (not done today yet) · best 1 · January 2027: 1 of 2 days');
  assert.equal(r.items[3].value, 'streak 1 day (not done today yet) · best 1 · January 2027: 1 of 2 days'); // two lines for 1 Jan are merged
  const dec = app.spec.compute(Object.assign(v, { month: '2026-12' }));
  assert.equal(dec.items[1].value, 'streak 4 days · best 4 · December 2026: 2 of 31 days');
  const later = app.spec.compute(Object.assign(v, { month: '2027-03' }));
  assert.equal(later.bars[0].display, 'month not started');
});

test('bad input is refused with a friendly message', () => {
  const v = base('2026-12-06');
  assert.throws(() => app.spec.compute(Object.assign({}, v, { log: [{ date: '2026-12-01', done: 'Swim' }] })), /"Swim" is not one of your habits/);
  assert.throws(() => app.spec.compute(Object.assign({}, v, { log: [{ date: '2026-12-01', done: '4' }] })), /no habit number 4/);
  assert.throws(() => app.spec.compute(Object.assign({}, v, { habits: 'Read\nRun', log: [{ date: '2026-12-01', done: 'R' }] })), /could be Read or Run/);
  assert.throws(() => app.spec.compute(Object.assign({}, v, { log: [{ date: '1/12/2026', done: 'Walk' }] })), /date on log line 1/);
  assert.throws(() => app.spec.compute(Object.assign({}, v, { habits: 'Walk\nwalk' })), /listed twice/);
  assert.throws(() => app.spec.compute(Object.assign({}, v, { habits: '' })), /at least one habit/);
  assert.throws(() => app.spec.compute(Object.assign({}, v, { month: 'December' })), /like 2026-12/);
  assert.throws(() => app.spec.compute(Object.assign({}, v, { month: '2026-13' })), /at most 12/);
});
