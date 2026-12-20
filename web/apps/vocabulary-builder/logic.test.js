const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseList, round, distance } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
const run = o => spec.compute(Object.assign({}, base, o));
const words = parseList(base.words);
const order = (n, seed) => round(words, n, seed, false).map(q => words[q.i].word);

test('reads word - meaning | example lines in three styles, Urdu included', () => {
  const w = parseList('candid - honest; صاف گو\nfrugal: careful with money | a frugal life\nvivid = bright');
  assert.deepEqual(w, [{ word: 'candid', meaning: 'honest; صاف گو', example: '' }, { word: 'frugal', meaning: 'careful with money', example: 'a frugal life' }, { word: 'vivid', meaning: 'bright', example: '' }]);
  assert.equal(words.length, 10);
});

test('a round asks each word once, and the same round number gives the same order', () => {
  const a = order(10, 1);
  assert.equal(new Set(a).size, 10);
  assert.deepEqual(a, order(10, 1));
  assert.notDeepEqual(a, order(10, 2));
  assert.equal(order(3, 1).length, 3);
});

test('typing mode marks answers: 3 right and 1 wrong = 3 / 4 (75%), case and spaces ignored, wrong word listed to revise', () => {
  const q = order(4, 1);
  const r = run({ answers: [q[0].toUpperCase(), '  ' + q[1] + ' ', q[2], 'zzzz'].join('\n') });
  assert.equal(r.items[0].value, '3 / 4 (75%)');
  assert.equal(r.items[1].value, '4 of 10');
  assert.equal(r.items[2].value, q[3]);
  assert.equal(r.table.rows[3][3], '✗');
  assert.equal(r.table.rows[3][4].split(' — ')[0], q[3]);
});

test('one-letter slips are flagged (distance 1: tedius, tedoius; swapped letters count as one)', () => {
  assert.equal(distance('tedius', 'tedious'), 1);
  assert.equal(distance('tedoius', 'tedious'), 1); // a swap of i and o
  assert.equal(distance('frugle', 'frugal'), 2);
  const r = run({ answers: order(1, 1)[0].slice(0, -1), count: '1' }); // last letter dropped
  assert.equal(r.table.rows[0][3], '✗ (one letter off)');
});

test('pick mode: 4 choices, each with exactly one right meaning; a b c d answers are checked', () => {
  const qs = round(words, 3, 1, true);
  for (const q of qs) { assert.equal(q.opts.length, 4); assert.equal(new Set(q.opts).size, 4); assert.equal(q.opts[q.answer], q.i); }
  const letters = qs.map(q => 'abcd'[q.answer]);
  const r = run({ mode: 'choose', count: '3', answers: letters.join('\n') });
  assert.equal(r.items[0].value, '3 / 3 (100%)');
  const wrong = run({ mode: 'choose', count: '3', answers: 'abcd'[(qs[0].answer + 1) % 4] });
  assert.equal(wrong.items[0].value, '0 / 1 (0%)');
});

test('list mode shows the list A to Z with counts', () => {
  const r = run({ mode: 'list' });
  assert.deepEqual(r.items.map(i => i.value), ['10', '4', 'meticulous']);
  assert.equal(r.table.rows[0][0], 'ambiguous');
});

test('refuses bad lists and answers with a friendly message', () => {
  assert.throws(() => run({ words: '' }), /Add some words/);
  assert.throws(() => run({ words: 'justaword' }), /word - meaning/);
  assert.throws(() => run({ words: 'vivid - bright\nVivid - clear' }), /twice/);
  assert.throws(() => run({ mode: 'choose', words: 'vivid - bright' }), /at least 2 words/);
  assert.throws(() => run({ mode: 'choose', count: '2', answers: 'e' }), /letter from a to d/);
  assert.throws(() => run({ count: '2', answers: 'a\nb\nc' }), /3 answer lines but this round has 2/);
  assert.throws(() => run({ count: '0' }), /at least 1/);
  assert.throws(() => run({ seed: 'x' }), /valid number/);
  assert.throws(() => run({ mode: 'exam' }), /Choose a valid mode/);
});
