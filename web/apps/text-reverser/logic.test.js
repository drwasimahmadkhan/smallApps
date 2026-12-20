const test = require('node:test');
const assert = require('node:assert/strict');
const { reverse, revWords, revChars, spec } = require('./logic.js');

test('every character: whole text reverses, last line first', () => {
  assert.equal(reverse('Hello World', 'chars').text, 'dlroW olleH');
  assert.equal(reverse('ab\ncd', 'chars').text, 'dc\nba');
  assert.equal(reverse('ab\ncd', 'chars', { perLine: true }).text, 'ba\ndc');
});

test('emoji with skin tone, flags and accents stay whole', () => {
  assert.equal(revChars('a👍🏽b'), 'b👍🏽a');
  assert.equal(revChars('🇵🇰x'), 'x🇵🇰');
  assert.equal(revChars('éx'), 'xé'); // e + combining acute stays together
});

test('word order keeps each gap, letters mode keeps word order', () => {
  assert.equal(revWords('one two  three'), 'three two  one');
  assert.equal(reverse('Hello, world!', 'words').text, 'world! Hello,');
  assert.equal(reverse('Hello world', 'letters').text, 'olleH dlrow');
  assert.equal(reverse('a\nb\nc', 'lines').text, 'c\nb\na');
});

test('Windows line breaks are kept intact and blank lines can be dropped', () => {
  assert.equal(reverse('ab\r\ncd', 'chars').text, 'dc\r\nba');
  assert.equal(reverse('a\n\nb', 'lines', { skipBlank: true }).text, 'b\na');
  assert.equal(reverse('a\n\nb', 'lines').text, 'b\n\na');
});

test('form result counts lines, words and characters', () => {
  const r = spec.compute({ text: 'One two\nthree', mode: 'lines', perLine: false, skipBlank: false });
  assert.equal(r.text, 'three\nOne two');
  assert.deepEqual(r.items.slice(1).map(i => i.value), ['2', '3', '12']); // 7 + 5 characters
});

test('refuses empty text, a bad mode and huge text with a friendly message', () => {
  assert.throws(() => spec.compute({ text: '   ', mode: 'chars' }), /Type or paste some text/);
  assert.throws(() => spec.compute({ text: 'abc', mode: 'sideways' }), /Choose what to reverse/);
  assert.throws(() => spec.compute({ text: 'x'.repeat(500001), mode: 'chars' }), /too long/);
});
