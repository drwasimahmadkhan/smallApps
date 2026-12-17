const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, plan } = require('./logic.js');
const chores = [{ chore: 'Dishes', effort: '3' }, { chore: 'Laundry', effort: '2' }, { chore: 'Take out trash', effort: '1' }, { chore: 'Clean bathroom', effort: '3' }];
const base = { people: 'Ali, Sara, Bilal', chores, every: 'week', start: '2026-12-21', periods: '3', today: '2026-12-29' };

test('defaults by hand: week 1 Ali has dishes and bathroom, then every chore moves one person along', () => {
  const r = spec.compute(base);
  assert.deepEqual(r.table.columns, ['Week', 'Ali', 'Sara', 'Bilal']);
  assert.deepEqual(r.table.rows[0], ['2026-12-21 to 2026-12-27', 'Dishes, Clean bathroom', 'Laundry', 'Take out trash']);
  assert.deepEqual(r.table.rows[1], ['2026-12-28 to 2027-01-03', 'Take out trash', 'Dishes, Clean bathroom', 'Laundry']);
  assert.deepEqual(r.table.rows[2], ['2027-01-04 to 2027-01-10', 'Laundry', 'Take out trash', 'Dishes, Clean bathroom']);
});

test('over 3 weeks each of 3 people carries 9 of the 27 effort points', () => {
  const r = spec.compute(base);
  assert.deepEqual(r.bars.map(b => b.value), [9, 9, 9]);
  assert.equal(r.bars[0].display, '9 points (33%)');
  assert.match(r.note, /everyone does every chore equally often/);
  const two = spec.compute(Object.assign({}, base, { periods: '2' }));
  assert.deepEqual(two.bars.map(b => b.value), [7, 8, 3]); // Ali 6 + 1, Sara 2 + 6, Bilal 1 + 2
  assert.match(two.note, /effort points differ/);
});

test('this week from today: 29 Dec is in week 2; before the start and long after it', () => {
  const r = spec.compute(base);
  assert.deepEqual(r.items.map(i => i.value), ['Week 2, from 2026-12-28', 'Take out trash', 'Dishes, Clean bathroom', 'Laundry']);
  assert.equal(spec.compute(Object.assign({}, base, { today: '2026-12-01' })).items[0].value, 'The chart starts on Monday, 21 December 2026');
  const later = spec.compute(Object.assign({}, base, { today: '2027-01-11' })); // week 4 = same as week 1
  assert.equal(later.items[0].value, 'Week 4, from 2027-01-11 (past the printed chart; the rotation carries on)');
  assert.equal(later.items[1].value, 'Dishes, Clean bathroom');
});

test('daily rotation with more people than chores leaves someone free', () => {
  const r = spec.compute({ people: 'A, B, C', chores: [{ chore: 'Cook', effort: '' }], every: 'day', start: '2026-12-21', periods: '3', today: '2026-12-22' });
  assert.deepEqual(r.table.rows.map(x => x[0]), ['Mon 2026-12-21', 'Tue 2026-12-22', 'Wed 2026-12-23']);
  assert.deepEqual(r.table.rows[1], ['Tue 2026-12-22', '—', 'Cook', '—']);
  assert.deepEqual(r.items.slice(1).map(i => i.value), ['Free', 'Cook', 'Free']);
  assert.deepEqual(plan(['x', 'y'], [{ chore: 'c', effort: 2 }], 4).load, [4, 4]);
});

test('refuses bad people, chores and lengths with a clear message', () => {
  assert.throws(() => spec.compute(Object.assign({}, base, { people: 'Ali' })), /at least two people/);
  assert.throws(() => spec.compute(Object.assign({}, base, { people: 'Ali, ali' })), /different name/);
  assert.throws(() => spec.compute(Object.assign({}, base, { chores: [] })), /at least one chore/);
  assert.throws(() => spec.compute(Object.assign({}, base, { chores: [{ chore: 'X', effort: '11' }] })), /at most 10/);
  assert.throws(() => spec.compute(Object.assign({}, base, { periods: '0' })), /at least 1/);
  assert.throws(() => spec.compute(Object.assign({}, base, { every: 'month' })), /Choose a valid rotation/);
  assert.throws(() => spec.compute(Object.assign({}, base, { start: '21-12-2026' })), /YYYY-MM-DD/);
});
