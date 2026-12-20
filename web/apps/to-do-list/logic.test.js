const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { spec, readTasks, sortTasks, status } = require('./logic.js');
const tasks = [
  { task: 'Pay gas bill', due: '2026-12-20', priority: 'high', done: 'no' },
  { task: 'Book car service', due: '', priority: 'normal', done: 'no' },
  { task: 'Buy school uniform', due: '2026-12-10', priority: 'normal', done: 'yes' }
];
const base = { tasks, today: '2026-12-16', hideDone: false };

test('defaults on 16 Dec 2026: two to do, one due within a week, one of three done', () => {
  const r = spec.compute(base);
  assert.deepEqual(r.items.map(i => i.value), ['2', '0', '0', '1', '1 of 3 (33%)']);
  assert.deepEqual(r.table.rows[0], ['Due in 4 days', 'Pay gas bill', '2026-12-20', 'High']);
  assert.equal(r.text, '[ ] Pay gas bill (due 2026-12-20) !\n[ ] Book car service\n[x] Buy school uniform (due 2026-12-10)');
});

test('sorted: overdue first, then by date, high priority before low on the same day, undated last, done at the end', () => {
  const today = L.parseDate('2026-12-16');
  const t = sortTasks(readTasks([
    { task: 'A', due: '2026-12-18', priority: 'low', done: 'no' },
    { task: 'B', due: '2026-12-18', priority: 'high', done: 'no' },
    { task: 'C', due: '2026-12-14', priority: 'normal', done: 'no' },
    { task: 'D', due: '', priority: 'high', done: 'no' },
    { task: 'E', due: '2026-12-01', priority: 'high', done: 'yes' }
  ], today));
  assert.deepEqual(t.map(x => x.task), ['C', 'B', 'A', 'D', 'E']);
  assert.deepEqual(t.map(status), ['Overdue by 2 days', 'Due in 2 days', 'Due in 2 days', 'No due date', 'Done']);
});

test('today, tomorrow and hiding finished tasks', () => {
  const r = spec.compute({ ...base, today: '2026-12-19', hideDone: true });
  assert.equal(r.table.rows.length, 2);
  assert.equal(r.table.rows[0][0], 'Due tomorrow');
  assert.equal(spec.compute({ ...base, today: '2026-12-20' }).items[2].value, '1');
  assert.equal(spec.compute({ ...base, today: '2026-12-25' }).items[1].value, '1');
});

test('an empty list is a friendly message, not an error; blank rows are skipped', () => {
  const r = spec.compute({ ...base, tasks: [{ task: '', due: '', priority: 'normal', done: 'no' }] });
  assert.match(r.items[0].value, /None yet/);
  assert.equal(r.table, undefined);
});

test('refuses bad dates and a due date without a task', () => {
  assert.throws(() => spec.compute({ ...base, tasks: [{ task: 'X', due: '2026-02-30', priority: 'normal', done: 'no' }] }), /not a real calendar date/);
  assert.throws(() => spec.compute({ ...base, tasks: [{ task: '', due: '2026-12-30', priority: 'normal', done: 'no' }] }), /Row 1: type the task/);
  assert.throws(() => spec.compute({ ...base, today: '16/12/2026' }), /valid date for Today/);
  assert.throws(() => spec.compute({ ...base, tasks: [{ task: 'X', due: '', priority: 'urgent', done: 'no' }] }), /choose a priority/);
});
