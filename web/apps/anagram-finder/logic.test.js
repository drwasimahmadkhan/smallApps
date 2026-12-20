const test = require('node:test');
const assert = require('node:assert/strict');
const { compare, spec } = require('./logic.js');

test('listen and silent are anagrams; case does not matter', () => {
  const r = compare('Listen', 'SILENT');
  assert.equal(r.anagram, true);
  assert.equal(r.sorted, 'eilnst');
  assert.equal(compare('Listen', 'Listen').same, true);
});

test('spaces and punctuation can be ignored', () => {
  assert.equal(compare('Dormitory', 'Dirty room!').anagram, true);
  const strict = compare('Dormitory', 'Dirty room', { ignoreSpaces: false });
  assert.equal(strict.anagram, false);
  assert.equal(strict.extra, '(space)');
});

test('shows which letters are missing or left over', () => {
  const r = compare('apple', 'pale'); // apple has two p, pale one
  assert.equal(r.anagram, false);
  assert.equal(r.missing, 'p');
  assert.equal(r.extra, '');
  const s = compare('stressed', 'desert');
  assert.equal(s.missing, 's ×2');
});

test('accents count unless told to ignore them', () => {
  assert.equal(compare('Café', 'face').anagram, false);
  assert.equal(compare('Café', 'face', { ignoreAccents: true }).anagram, true);
  assert.equal(compare('سلام', 'مالس').anagram, true);
});

test('defaults: three of four are anagrams of Listen', () => {
  const r = spec.compute({ word: 'Listen', others: 'Silent\nEnlist\nTinsel\nListens', ignoreSpaces: true, ignoreAccents: false });
  assert.equal(r.items[0].value, 'Yes, same letters');
  assert.equal(r.items[1].value, '3 of 4');
  assert.deepEqual(r.table.rows[3], ['Listens', 'No', '—', 's']);
  assert.equal(r.text, 'Silent\nEnlist\nTinsel');
});

test('refuses empty words and words with no letters', () => {
  assert.throws(() => spec.compute({ word: ' ', others: 'a', ignoreSpaces: true }), /Type the first word/);
  assert.throws(() => spec.compute({ word: 'abc', others: '\n \n', ignoreSpaces: true }), /at least one word/);
  assert.throws(() => spec.compute({ word: '?!', others: 'a', ignoreSpaces: true }), /no letters/);
});
