const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, splitNotes } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
const run = o => spec.compute(Object.assign({}, base, o));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('example pad counted by hand: 3 notes, 8 + 10 + 9 = 27 words, 182 characters', () => {
  const r = run({});
  assert.equal(item(r, 'Notes'), '3');
  assert.equal(item(r, 'Words'), '27');
  assert.equal(item(r, 'Characters'), '182');
  assert.deepEqual(r.table.rows.map(x => [x[0], x[1], x[2]]), [[1, 'Shopping', 8], [2, 'Call the plumber', 10], [3, 'Book ideas', 9]]);
  assert.equal(r.table.rows[1][3], 'Kitchen tap leaking, ask for Saturday morning');
  assert.equal(r.filename, 'notes-backup.txt');
});

test('search needs every word; open one note to copy just it; list orders', () => {
  assert.equal(item(run({ search: 'SATURDAY' }), 'Notes matching "SATURDAY"'), '1 of 3');
  assert.equal(item(run({ search: 'the' }), 'Notes matching "the"'), '2 of 3'); // "the plumber", "The Reluctant"
  assert.equal(item(run({ search: 'the atta' }), 'Notes matching "the atta"'), '0 of 3');
  const o = run({ open: '2' });
  assert.equal(o.text, 'Call the plumber\nKitchen tap leaking, ask for Saturday morning');
  assert.equal(item(o, 'Open note'), '2. Call the plumber');
  assert.deepEqual(run({ order: 'title' }).table.rows.map(x => x[0]), [3, 2, 1]);
  assert.deepEqual(run({ order: 'longest' }).table.rows.map(x => x[0]), [2, 3, 1]);
});

test('splitting: dashes of any length, blank lines and empty notes are skipped, Urdu works', () => {
  const n = splitNotes('\n\nFirst\n  -----  \n\n---\nدوسرا نوٹ\nایک دو\n---\n');
  assert.deepEqual(n.map(x => [x.title, x.words]), [['First', 1], ['دوسرا نوٹ', 4]]);
  assert.match(run({ pad: '   \n---\n' }).items[0].value, /None yet/);
});

test('refuses a note number that does not exist and an oversized pad', () => {
  assert.throws(() => run({ open: '4' }), /at most 3/);
  assert.throws(() => run({ open: 'two' }), /valid number/);
  assert.throws(() => run({ open: '1.5' }), /whole number/);
  assert.throws(() => run({ pad: 'x'.repeat(500001) }), /keep it under 500,000/);
  assert.throws(() => run({ order: 'newest' }), /valid order/);
});
