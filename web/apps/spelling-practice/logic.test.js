const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, LISTS, makeTest, clue, customList } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
const run = o => spec.compute(Object.assign({}, base, o));
const words = makeTest(LISTS.early[1], 10, 1).map(w => w[0]);

test('every built-in word has a sentence that uses it, and the clue blanks out only that word', () => {
  for (const k of Object.keys(LISTS)) {
    assert.equal(LISTS[k][1].length, 12);
    for (const [w, s] of LISTS[k][1]) assert.ok(new RegExp(w, 'i').test(s), `${w} is in its sentence`);
  }
  assert.equal(clue('Wednesday', 'We have sports on Wednesday.'), 'We have sports on _________.');
  assert.equal(clue('again', 'Against all odds, again.'), 'Against all odds, _____.'); // "Against" is left alone
});

test('a test takes 10 different words from the list; the same test number gives the same order', () => {
  assert.equal(new Set(words).size, 10);
  for (const w of words) assert.ok(LISTS.early[1].some(x => x[0] === w));
  assert.deepEqual(words, makeTest(LISTS.early[1], 10, 1).map(w => w[0]));
  assert.notDeepEqual(words, makeTest(LISTS.early[1], 10, 2).map(w => w[0]));
});

test('marks as you go and reveals the right spellings only at the end', () => {
  const mid = run({ answers: `${words[0]}\nfrend`, clues: true });
  assert.equal(mid.items[0].label, 'Word 3 of 10');
  assert.equal(mid.items[1].value, '1 of 2');
  assert.match(mid.text, /^ 1\. .* ✓\n 2\. frend {2}✗/);
  assert.equal(mid.table, undefined);
  assert.match(mid.items[3].value, /letters, starts with/);
  // 8 right (one in capitals) and 2 wrong = 8 / 10 = 80%
  const typed = words.map((w, i) => (i === 0 ? w.toUpperCase() : i >= 8 ? w + 'x' : w));
  const end = run({ answers: typed.join('\n') });
  assert.equal(end.items[0].value, '8 / 10 spelled correctly (80%)');
  assert.deepEqual(end.table.rows[9], [10, words[9] + 'x', words[9], '✗']);
});

test('own words with optional sentences; a short list makes a shorter test', () => {
  assert.deepEqual(customList('mosque | We pray at the mosque.\nkitab'), [['mosque', 'We pray at the mosque.'], ['kitab', '']]);
  const r = run({ list: 'custom', custom: 'mosque | We pray at the mosque.\nkitab', count: '5', clues: true });
  assert.equal(r.items[0].label, 'Word 1 of 2');
  assert.match(r.note, /visible/);
});

test('without speech (as here, outside a browser) the app says so instead of failing', () => {
  assert.match(run({}).items[2].value, /cannot read aloud/);
  assert.match(run({ speak: false }).items[2].value, /^Off/);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ list: 'custom', custom: '' }), /Type your own words/);
  assert.throws(() => run({ list: 'custom', custom: 'two3 words' }), /letters only/);
  assert.throws(() => run({ list: 'custom', custom: 'cat\nCat' }), /twice/);
  assert.throws(() => run({ list: 'urdu' }), /Choose a valid word list/);
  assert.throws(() => run({ count: '0' }), /at least 1/);
  assert.throws(() => run({ seed: 'abc' }), /valid number/);
  assert.throws(() => run({ count: '2', answers: 'a\nb\nc' }), /test has 2 words/);
});
