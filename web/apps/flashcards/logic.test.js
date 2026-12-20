const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseDeck, parseLog, schedule } = require('./logic.js');
const L = require('../../shared/lib.js');
const base = {};
for (const i of spec.inputs) base[i.id] = typeof i.value === 'function' ? i.value() : i.value;
const LOG = '2026-12-14: 1y 2y 3n 4y\n2026-12-15: 1y 3n\n2026-12-16: 3y 5y 6n';
const run = o => spec.compute(Object.assign({}, base, { today: '2026-12-17', log: LOG }, o));

test('Leitner boxes by hand: y moves a card up one box (1, 2, 4, 8, 16, 32 days), n sends it back to box 1', () => {
  const today = L.parseDate('2026-12-31');
  const st = schedule(2, parseLog('2026-12-01: 1y 2y\n2026-12-02: 1y 2n\n2026-12-04: 1y\n2026-12-08: 1y', 2, today));
  // card 1: 1 Dec box 1 -> due 2 Dec; 2 Dec box 2 -> 4 Dec; 4 Dec box 3 -> 8 Dec; 8 Dec box 4 -> 16 Dec
  assert.equal(st[0].box, 4);
  assert.equal(L.formatDate(st[0].due), '2026-12-16');
  // card 2: known once then forgotten: box 1, due the next day, one lapse
  assert.deepEqual([st[1].box, L.formatDate(st[1].due), st[1].lapses], [1, '2026-12-03', 1]);
});

test('the sample log on 17 Dec: 5 reviews due (two of them 2 days overdue) plus 2 new cards, card 3 waits until 18 Dec', () => {
  const r = run({});
  assert.equal(r.items[0].value, '7 cards (5 reviews, 2 new)');
  assert.equal(r.items[3].value, '67% of 9 reviews'); // 6 of 9 y's
  assert.match(r.text, /^Cards to study today \(7\):\n {2}2\. Chemical formula of water \(overdue 2 days\)/);
  assert.match(r.text, /2026-12-17: 2\? 4\? 1\? 5\? 6\? 7\? 8\?$/);
  assert.deepEqual(r.table.rows[2].slice(2), [2, 3, 2, '2026-12-16', '2026-12-18', 'In 1 day']);
  assert.doesNotMatch(r.text, /Islamabad/); // backs stay hidden
  assert.match(run({ show: true }).text, /Capital of Pakistan {2}→ {2}Islamabad/);
});

test('after logging today\'s session nothing is due and the next review date is shown; new cards respect the daily limit', () => {
  const r = run({ log: LOG + '\n2026-12-17: 2y 4y 1y 5n 6y 7y 8n' });
  assert.equal(r.items[0].value, '0 cards (0 reviews, 0 new)');
  assert.match(r.text, /Nothing due today\. Next review: Friday, 18 December 2026\./);
  const fresh = run({ log: '', newPerDay: '3' });
  assert.equal(fresh.items[0].value, '3 cards (0 reviews, 3 new)');
  assert.equal(fresh.items[2].value, '5');
  // "?" left in a copied template line is simply not counted yet
  assert.equal(run({ log: LOG + '\n2026-12-17: 2y 4?' }).items[0].value, '6 cards (4 reviews, 2 new)');
});

test('deck lines need front | back', () => {
  assert.deepEqual(parseDeck('a | b\n\n# note\nc|d'), [{ front: 'a', back: 'b' }, { front: 'c', back: 'd' }]);
  assert.throws(() => parseDeck('no bar here'), /needs a \|/);
  assert.throws(() => parseDeck('front |'), /both a front and a back/);
});

test('refuses bad logs and settings with a friendly message', () => {
  assert.throws(() => run({ deck: '' }), /Add some cards/);
  assert.throws(() => run({ log: '2026-12-18: 1y' }), /after today/);
  assert.throws(() => run({ log: '17 Dec: 1y' }), /start with a date/);
  assert.throws(() => run({ log: '2026-12-16: 9y' }), /no card 9/);
  assert.throws(() => run({ log: '2026-12-16: 1maybe' }), /then y or n/);
  assert.throws(() => run({ log: '2026-02-30: 1y' }), /not a real calendar date/);
  assert.throws(() => run({ newPerDay: '-1' }), /at least 0/);
  assert.throws(() => run({ today: '' }), /valid date/);
});
