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
test('defaults: 19 words, 3 sentences, 5 sec to read at 230 wpm', () => {
  const r = app.spec.compute({ text: 'Paste or type your text here. It is counted as you type.\n\nReading time assumes 230 words per minute.', read: '230', speak: '140' });
  assert.equal(r.items[0].value, '19');
  assert.equal(r.items[3].value, '3');
  assert.equal(r.items[6].value, '5 sec'); // 19 / 230 min = 4.96 s
  assert.equal(r.items[7].value, '8 sec'); // 19 / 140 min = 8.1 s
});
test('custom reading speed: 460 words at 230 wpm = 2 min', () => {
  const r = app.spec.compute({ text: 'word '.repeat(460), read: '230', speak: '140' });
  assert.equal(r.items[6].value, '2 min 0 sec');
  assert.equal(r.items[8].value, '4.0 letters');
  assert.throws(() => app.spec.compute({ text: 'a', read: '0', speak: '140' }), /at least 50/);
  assert.throws(() => app.spec.compute({ text: 'a', read: '200', speak: 'fast' }), /valid number/);
});
