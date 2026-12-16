const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { spec, classify, quadrant } = require('./logic.js');
const tasks = [
  { task: 'Pay electricity bill', important: 'yes', urgent: 'auto', due: '2026-12-18' },
  { task: 'Prepare for exam next month', important: 'yes', urgent: 'no', due: '' },
  { task: 'Reply to the group chat', important: 'no', urgent: 'yes', due: '' },
  { task: 'Scroll social media', important: 'no', urgent: 'no', due: '' },
  { task: 'Fix the leaking tap', important: 'yes', urgent: 'auto', due: '' }
];
const base = { tasks, today: '2026-12-16', within: '2' };

test('the four boxes', () => {
  assert.equal(quadrant(true, true), 'do');
  assert.equal(quadrant(true, false), 'schedule');
  assert.equal(quadrant(false, true), 'delegate');
  assert.equal(quadrant(false, false), 'drop');
});

test('defaults on 16 Dec 2026: the bill due in 2 days is urgent, the tap with no date is not', () => {
  const r = spec.compute(base);
  assert.deepEqual(r.items.map(i => i.value), ['1', '2', '1', '1', '0']);
  assert.deepEqual(r.table.rows[0], ['Pay electricity bill', 'Do now', 'Yes', 'Yes', '2026-12-18 (2 days left)']);
  assert.equal(r.table.rows[2][0], 'Fix the leaking tap');
  assert.match(r.text, /^DO NOW \(urgent and important\)\n- Pay electricity bill \(2 days left, 2026-12-18\)/);
});

test('due-date urgency: 3 days left is not urgent within 2 days; overdue always is', () => {
  const today = L.parseDate('2026-12-15');
  const t = classify([{ task: 'A', important: 'yes', urgent: 'auto', due: '2026-12-18' }, { task: 'B', important: 'no', urgent: 'auto', due: '2026-12-10' }], today, 2);
  assert.equal(t[0].q, 'schedule'); // 3 days left
  assert.equal(t[1].q, 'delegate'); // 5 days overdue
  assert.equal(t[1].left, -5);
  const r = spec.compute({ ...base, today: '2026-12-20' });
  assert.equal(r.items[4].value, '1');
  assert.equal(r.table.rows[0][4], '2026-12-18 (overdue by 2 days)');
});

test('blank rows are skipped; a date-only row needs a task name', () => {
  const r = spec.compute({ ...base, tasks: [{ task: '', important: 'yes', urgent: 'auto', due: '' }, tasks[1]] });
  assert.equal(r.items[1].value, '1');
  assert.throws(() => spec.compute({ ...base, tasks: [tasks[0], { task: '', important: 'yes', urgent: 'auto', due: '2026-12-20' }] }), /Row 2: type the task/);
});

test('refuses bad dates, numbers and an empty list', () => {
  assert.throws(() => spec.compute({ ...base, tasks: [] }), /at least one task/);
  assert.throws(() => spec.compute({ ...base, today: '2026-02-30' }), /not a real calendar date/);
  assert.throws(() => spec.compute({ ...base, tasks: [{ task: 'X', important: 'yes', urgent: 'auto', due: '18/12/2026' }] }), /Row 1 due date/);
  assert.throws(() => spec.compute({ ...base, within: 'soon' }), /valid number for Urgent within/);
  assert.throws(() => spec.compute({ ...base, within: '-1' }), /at least 0/);
});
