const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, find, withTone, codes, LIST } = require('./logic.js');
const base = { q: 'heart', cat: 'all', tone: 'none', pick: '' };
const run = o => spec.compute(Object.assign({}, base, o));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;
const names = q => find(q, 'all').map(e => e.name);

test('search by Unicode name, extra words and Roman Urdu', () => {
  assert.deepEqual(names('tears of joy'), ['face with tears of joy']);
  assert.deepEqual(names('chai'), ['hot beverage', 'teacup without handle']);
  assert.deepEqual(names('shukriya'), ['folded hands']);
  assert.ok(names('mubarak').includes('party popper'));
  assert.deepEqual(names('flag pak'), ['flag: Pakistan']); // every word must match the start of a word
  assert.deepEqual(find('', 'flags').length, 13);
});

test('one result by number goes in the copy box, with its code points', () => {
  const r = run({ q: 'thumbs up', pick: '1' });
  assert.equal(r.text, '👍');
  assert.equal(item(r, 'Code points'), 'U+1F44D');
  assert.equal(run({ q: 'red heart' }).text, '❤️');
  assert.equal(codes('❤️'), 'U+2764 U+FE0F');
});

test('skin tones by hand: U+1F44D + U+1F3FD; the variation selector of ✌️ is replaced; non-human emoji unchanged', () => {
  assert.equal(codes(run({ q: 'thumbs up', tone: 'medium', pick: '1' }).text), 'U+1F44D U+1F3FD');
  assert.equal(codes(run({ q: 'victory', tone: 'dark', pick: '1' }).text), 'U+270C U+1F3FF');
  const doc = LIST.find(e => e.name === 'health worker');
  assert.equal(codes(withTone(doc, '\u{1F3FB}')), 'U+1F9D1 U+1F3FB U+200D U+2695 U+FE0F');
  assert.equal(run({ q: 'red heart', tone: 'dark', pick: '1' }).text, '❤️');
});

test('category filter, all results, and nothing found is a friendly message', () => {
  const r = run({ q: 'heart', cat: 'hearts' });
  assert.equal(r.table.rows[0][2], 'red heart');
  assert.match(item(r, 'Found'), / in Hearts and signs$/);
  assert.equal(run({ q: 'chai' }).text, '☕ 🍵');
  assert.match(run({ q: 'xylophone' }).items[0].value, /Nothing matches "xylophone"/);
  assert.equal(new Set(LIST.map(e => e.ch)).size, LIST.length); // no emoji listed twice
});

test('refuses a result number that is not in the list, and unknown options', () => {
  assert.throws(() => run({ q: 'chai', pick: '3' }), /at most 2/);
  assert.throws(() => run({ q: 'chai', pick: 'one' }), /valid number/);
  assert.throws(() => run({ cat: 'vehicles' }), /valid category/);
  assert.throws(() => run({ tone: 'purple' }), /valid skin tone/);
});
