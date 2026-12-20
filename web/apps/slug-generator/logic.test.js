const test = require('node:test');
const assert = require('node:assert/strict');
const { slugify, slugifyAll, spec } = require('./logic.js');
const base = { sep: '-', maxLength: 0, unicode: false, lower: true, stopWords: false, unique: false };

test('punctuation, accents, ampersand and apostrophes', () => {
  assert.equal(slugify('Hello, World!', base), 'hello-world');
  assert.equal(slugify('Café Déjà Vu', base), 'cafe-deja-vu');
  assert.equal(slugify('Rock & Roll', base), 'rock-and-roll');
  assert.equal(slugify('Don’t Stop', base), 'dont-stop');
  assert.equal(slugify('Straße in Łódź', base), 'strasse-in-lodz');
  assert.equal(slugify('  --Multiple   spaces-- ', base), 'multiple-spaces');
});
test('length limit cuts at a word boundary', () => {
  // "the-quick-brown-fox": the first 12 characters are "the-quick-br", inside "brown", so go back to "the-quick"
  assert.equal(slugify('The quick brown fox', { ...base, maxLength: 12 }), 'the-quick');
  // 10 characters end exactly on a separator: "the-quick-" -> "the-quick"
  assert.equal(slugify('The quick brown fox', { ...base, maxLength: 10 }), 'the-quick');
  // a single long word is cut hard
  assert.equal(slugify('Supercalifragilistic', { ...base, maxLength: 5 }), 'super');
});
test('unicode mode keeps Urdu; plain mode leaves nothing', () => {
  assert.equal(slugify('اردو زبان!', { ...base, unicode: true }), 'اردو-زبان');
  assert.equal(slugify('اردو زبان', base), '');
  assert.equal(slugify('Top 10 Tips', { ...base, sep: '_', lower: false }), 'Top_10_Tips');
});
test('stop words and numbered repeats', () => {
  assert.equal(slugify('The Art of War', { ...base, stopWords: true }), 'art-war');
  assert.equal(slugify('The And Of', { ...base, stopWords: true }), 'the-and-of');
  const r = slugifyAll('Post\npost!\nPOST', { ...base, unique: true });
  assert.deepEqual(r.map(x => x.slug), ['post', 'post-2', 'post-3']);
});
test('defaults: zakat title repeated gets -2', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  assert.equal(r.text, 'how-to-calculate-zakat-on-gold-and-silver\ncafe-deja-vu-10-best-recipes\ndont-miss-karachis-food-street\nhow-to-calculate-zakat-on-gold-and-silver-2');
  assert.equal(r.items[0].value, '4');
});
test('refuses bad input with a friendly message', () => {
  const d = { titles: 'x', sep: '-', maxLength: '60', charset: 'ascii', lower: true, stopWords: false, unique: true };
  assert.throws(() => spec.compute({ ...d, titles: '   ' }), /at least one title/);
  assert.throws(() => spec.compute({ ...d, maxLength: 'ten' }), /valid number/);
  assert.throws(() => spec.compute({ ...d, maxLength: '2' }), /at least 3/);
  assert.throws(() => spec.compute({ ...d, maxLength: '1.5' }), /whole number/);
});
test('thousands commas join numbers; hex lengths refused', () => {
  assert.equal(slugify('10,000 Rupees Prize', base), '10000-rupees-prize');
  assert.equal(slugify('1,5 and 3.5', base), '1-5-and-3-5');
  const d = { titles: 'x', sep: '-', maxLength: '0x10', charset: 'ascii', lower: true, stopWords: false, unique: true };
  assert.throws(() => spec.compute(d), /valid number/);
});
