const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
test('counts words, sentences, paragraphs', () => {
  const c = app.count("Hello world. It's a well-known fact!\n\nSecond para here?");
  assert.equal(c.words, 9); assert.equal(c.sentences, 3); assert.equal(c.paragraphs, 2); assert.equal(c.lines, 3);
});
test('urdu words and full stop', () => { const c = app.count('یہ ایک جملہ ہے۔ دوسرا جملہ'); assert.equal(c.words, 6); assert.equal(c.sentences, 2); });
test('empty text', () => { const c = app.count(''); assert.equal(c.words, 0); assert.equal(c.lines, 0); assert.equal(c.sentences, 0); });
test('emoji counts as one character', () => { assert.equal(app.count('👍a').chars, 2); });
