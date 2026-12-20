const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { spec, readCards, sortCards } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
base.today = '2026-12-17';
const run = o => spec.compute(Object.assign({}, base, o));
const card = (task, column, priority, due) => ({ task, column, priority: priority || 'normal', due: due || '' });

test('example board on 17 Dec 2026: one card per column, counts by hand', () => {
  const r = run({});
  assert.deepEqual(r.table.columns, ['Backlog (1)', 'To do (1)', 'Doing (1)', 'Done (1)']);
  assert.deepEqual(r.table.rows, [['Plan next week', 'Send invoice to client (!, due 2026-12-20)', 'Fix website contact form', 'Pay electricity bill (!, due 2026-12-15)']]);
  assert.deepEqual(r.items.map(i => i.value), ['1 of 3 allowed', '2 (1 in To do, 1 in Backlog)', '1 of 4 (25%)', '0']);
  assert.match(r.text, /## Done\n- \[x\] Pay electricity bill/);
});

test('moving a card is changing its column; overdue only for cards not done', () => {
  const cards = base.cards.map(c => ({ ...c }));
  cards[1].column = 'doing';
  const r = run({ cards, today: '2026-12-21' });
  assert.deepEqual(r.table.columns, ['Backlog (1)', 'To do (0)', 'Doing (2)', 'Done (1)']);
  assert.equal(r.table.rows[0][2], 'Send invoice to client (!, OVERDUE 2026-12-20)'); // high priority first in Doing
  assert.equal(r.table.rows[1][2], 'Fix website contact form');
  assert.equal(r.table.rows[1][1], '');
  assert.equal(r.items[3].value, '1'); // the done bill (due 15 Dec) is not overdue
});

test('work-in-progress limit warns when Doing is over it; 0 means no limit', () => {
  const cards = ['A', 'B', 'C', 'D'].map(t => card(t, 'doing'));
  assert.equal(run({ cards }).items[0].value, '4 of 3 allowed: over the limit by 1, finish something first');
  assert.equal(run({ cards, wip: '0' }).items[0].value, '4');
  assert.equal(run({ cards, wip: '4' }).items[0].value, '4 of 4 allowed');
});

test('sorting in a column: high first, then earliest due, undated last, then typed order', () => {
  const today = L.parseDate('2026-12-17');
  const c = sortCards(readCards([card('a', 'todo', 'low', '2026-12-18'), card('b', 'todo', 'normal', ''), card('c', 'todo', 'normal', '2026-12-30'), card('d', 'todo', 'high', ''), card('e', 'todo', 'normal', '')], today));
  assert.deepEqual(c.map(x => x.task), ['d', 'c', 'b', 'e', 'a']);
});

test('search, empty board and blank rows', () => {
  const r = run({ search: 'BILL' });
  assert.deepEqual(r.table.rows, [['', '', '', 'Pay electricity bill (!, due 2026-12-15)']]);
  assert.equal(r.items[4].value, '1 of 4');
  assert.match(r.text, /## To do\n- \[ \] Send invoice to client/); // the copy keeps the whole board
  assert.match(run({ cards: [card('', 'todo')] }).items[0].value, /Empty/);
});

test('refuses bad cards and settings with a friendly message', () => {
  assert.throws(() => run({ cards: [card('', 'todo', 'normal', '2026-12-20')] }), /Row 1: type the task/);
  assert.throws(() => run({ cards: [card('X', 'archive')] }), /valid column on row 1/);
  assert.throws(() => run({ cards: [card('X', 'todo', 'urgent')] }), /valid priority on row 1/);
  assert.throws(() => run({ cards: [card('X', 'todo', 'normal', '2026-02-30')] }), /not a real calendar date/);
  assert.throws(() => run({ wip: '-1' }), /at least 0/);
  assert.throws(() => run({ wip: 'three' }), /valid number/);
});
