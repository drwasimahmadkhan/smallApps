const test = require('node:test');
const assert = require('node:assert/strict');
const { check, longest, spec } = require('./logic.js');

test('classic sentence palindromes, ignoring spaces, punctuation and case', () => {
  assert.equal(check('A man, a plan, a canal: Panama').palindrome, true);
  assert.equal(check('Was it a car or a cat I saw?').palindrome, true);
  assert.equal(check('12321').palindrome, true);
  assert.equal(check('A man, a plan, a canal: Panama').compared, 'amanaplanacanalpanama');
});

test('strict mode counts spaces and capitals', () => {
  assert.equal(check('Never odd or even', 'strict').palindrome, false);
  assert.equal(check('racecar', 'strict').palindrome, true);
  assert.equal(check('Racecar', 'strict').palindrome, false);
});

test('word by word palindromes', () => {
  assert.equal(check('Fall leaves after leaves fall', 'words').palindrome, true);
  const r = check('Fall leaves after fall', 'words');
  assert.equal(r.palindrome, false);
  assert.equal(r.mismatch, '"leaves" (position 2) vs "after" (position 3)');
});

test('first difference and the longest palindrome inside', () => {
  const r = check('Hello');
  assert.equal(r.palindrome, false);
  assert.equal(r.mismatch, '"h" (position 1) vs "o" (position 5)');
  assert.equal(r.longest, 'll');
  assert.equal(longest(Array.from('abacdfgdcaba')).join(''), 'aba');
  assert.equal(longest(Array.from('forgeeksskeegfor')).join(''), 'geeksskeeg');
  assert.equal(longest(Array.from('a'.repeat(5000))).length, 5000); // fast even on long runs
});

test('defaults: four of five lines are palindromes', () => {
  const r = spec.compute({ text: 'Racecar\nA man, a plan, a canal: Panama\nNever odd or even\nHello world\n12321', mode: 'letters', ignoreAccents: true });
  assert.equal(r.items[0].value, 'Yes, a palindrome');
  assert.equal(r.items[1].value, '4 of 5 lines');
  assert.equal(r.items[3].value, '7');
  assert.deepEqual(r.table.rows[3].slice(1, 3), ['No', 'helloworld']);
  assert.equal(check('Ésé', 'letters', { ignoreAccents: true }).palindrome, true);
});

test('refuses empty text and a bad mode; symbols only are reported, not crashed', () => {
  assert.throws(() => spec.compute({ text: ' \n ', mode: 'letters' }), /Type a word or sentence/);
  assert.throws(() => spec.compute({ text: 'abba', mode: 'backwards' }), /Choose how to compare/);
  assert.throws(() => spec.compute({ text: 'a'.repeat(5001), mode: 'letters' }), /too long/);
  const r = spec.compute({ text: '?!', mode: 'letters', ignoreAccents: false });
  assert.equal(r.items[0].value, 'Nothing to compare');
});
