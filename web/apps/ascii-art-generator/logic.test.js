const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ text: 'HI', fill: 'hash', spacing: '1', width: '80', border: 'none' }, o));

test('HI drawn by hand from the font: H is 5 wide, I is 3, one space between', () => {
  const r = run({});
  assert.equal(r.text, ['#   # ###', '#   #  #', '#####  #', '#   #  #', '#   # ###'].join('\n'));
  assert.equal(r.items[0].value, '9 characters wide × 5 lines');
  assert.equal(run({ text: 'hi' }).text, r.text, 'lower case is drawn as capitals');
});

test('fill characters, letter spacing and borders', () => {
  assert.equal(run({ fill: 'letter', spacing: '0' }).text.split('\n')[0], 'H   HIII');
  assert.equal(run({ fill: 'block' }).text.split('\n')[2], '█████  █');
  const box = run({ border: 'box' }).text.split('\n');
  assert.equal(box[0], '+-----------+'); // 9 wide + 2 spaces = 11 dashes
  assert.equal(box[1], '| #   # ### |');
  assert.equal(box.length, 7);
  assert.equal(run({ border: 'slashes' }).text.split('\n')[1], '// #   #  #');
  // every glyph has 5 rows of equal width
  for (const [k, g] of Object.entries(app.G)) assert.ok(g.length === 5 && g.every(row => row.length === g[0].length), `glyph ${k}`);
});

test('wrapping: words move to a new banner line, long words are split', () => {
  // HELLO = 5 × 5 + 4 spaces = 29 wide; with " WORLD" it would be 63
  assert.deepEqual(app.wrap('HELLO WORLD', 1, 30), ['HELLO', 'WORLD']);
  assert.deepEqual(app.wrap('HELLO WORLD', 1, 63), ['HELLO WORLD']);
  // 3 letters = 17 wide, 4 would be 23 > 20
  assert.deepEqual(app.wrap('ABCDEFGHIJ', 1, 20), ['ABC', 'DEF', 'GHI', 'J']);
  const r = run({ text: 'HELLO WORLD', width: '30' });
  assert.equal(r.text.split('\n').length, 11); // 5 + blank + 5
  assert.equal(r.items[1].value, '2 ("HELLO", "WORLD")');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ text: '   ' }), /Type some text/);
  assert.throws(() => run({ text: 'سلام' }), /cannot be drawn/);
  assert.throws(() => run({ text: 'Hi 👋' }), /cannot be drawn/);
  assert.throws(() => run({ width: '10' }), /at least 20/);
  assert.throws(() => run({ spacing: 'x' }), /valid number/);
  assert.throws(() => run({ fill: 'toString' }), /Choose a valid drawing character/);
});

test('symbols drawn with themselves stay literal, and the # comment frame leaves room for "# "', () => {
  // "$" as its own fill must not be read as a replacement pattern: first row of $ is " ####"
  assert.equal(run({ text: '$', fill: 'letter' }).text.split('\n')[0], ' $$$$');
  const c = run({ text: 'HI', border: 'hashes' }).text.split('\n');
  assert.deepEqual([c[0], c.length], ['# #   # ###', 5]);
  // width 20 with a box leaves 16 inside: "HI" (9) fits, "HI HI" (5 + 1 + 3 + 1 + 3 for the space + 1 + 5 + 1 + 3 = 23) does not
  assert.equal(run({ text: 'HI HI', width: '20', border: 'box' }).items[1].value, '2 ("HI", "HI")');
});
