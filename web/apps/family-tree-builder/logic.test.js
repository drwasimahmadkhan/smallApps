const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => JSON.parse(JSON.stringify(Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]))));
const run = over => app.spec.compute(Object.assign(defaults(), over));
const P = (name, parent, born, spouse) => ({ name, parent: parent || '', born: born || '', spouse: spouse || '' });

test('defaults: 7 people over 4 generations drawn as a text tree, eldest child first', () => {
  const r = run({});
  assert.equal(r.text, 'Aslam family\n============\n\n'
    + 'Muhammad Aslam (b. 1938) + Zubaida\n'
    + '├── Tariq Aslam (b. 1962) + Nasreen\n'
    + '│   ├── Bilal (b. 1990) + Hira\n'
    + '│   │   └── Ayaan (b. 2018)\n'
    + '│   └── Sana (b. 1993)\n'
    + '└── Shazia (b. 1966) + Khalid\n'
    + '    └── Hamza (b. 1994)\n');
  assert.deepEqual(r.items.map(i => i.value), ['7', '4', 'Muhammad Aslam', 'Muhammad Aslam: 2 children']);
  assert.deepEqual(r.table.rows[3], ['Bilal', 3, 'Tariq Aslam', 1, 1990]);
});

test('SVG chart by hand: 3 childless people take 3 columns, so width = 20 + 20 + 3 × 180 - 20 = 560; 4 rows give 40 + 4 × 96 - 50 = 374', () => {
  const r = run({ output: 'svg', title: 'A & B' });
  assert.match(r.text, /^<svg xmlns="http:\/\/www\.w3\.org\/2000\/svg" width="560" height="374" viewBox="0 0 560 374"/);
  assert.match(r.text, /<title>A &amp; B<\/title>/);
  assert.equal((r.text.match(/<rect x=/g) || []).length, 7);
  // Muhammad Aslam sits at column (0.5 + 2) / 2 = 1.25: x = 20 + 1.25 × 180 = 245
  assert.match(r.text, /<rect x="245" y="20" width="160"/);
  assert.equal(r.filename, 'family-tree.svg');
});

test('children are sorted by birth year whatever the row order; two unrelated people make two trees; blank rows are skipped', () => {
  const r = run({ people: [P('Dada'), P('Younger', 'dada', '1970'), P('Elder', 'Dada', '1965'), P('', '', '', ''), P('Nana')] , title: '' });
  assert.equal(r.text, 'Dada\n├── Elder (b. 1965)\n└── Younger (b. 1970)\n\nNana\n');
  assert.equal(r.items[2].label, 'Separate trees');
  assert.equal(r.items[2].value, '2: Dada, Nana');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ people: [] }), /at least one person/);
  assert.throws(() => run({ people: [P('Ali'), P('ali')] }), /"ali" appears twice/);
  assert.throws(() => run({ people: [P('Ali', 'Ahmed')] }), /parent "Ahmed" of Ali is not in the list/);
  assert.throws(() => run({ people: [P('Ali', 'Ali')] }), /cannot be their own parent/);
  assert.throws(() => run({ people: [P('A', 'B'), P('B', 'A')] }), /loop/);
  assert.throws(() => run({ people: [P('Dad', '', '1990'), P('Son', 'Dad', '1980')] }), /Check the years/);
  assert.throws(() => run({ people: [P('Ali', '', 'nineteen')] }), /valid number for the birth year of Ali/);
  assert.throws(() => run({ people: [P('', 'Ali')] }), /Row 1: enter the person's name/);
  assert.throws(() => run({ output: 'pdf' }), /Choose a valid output/);
});
