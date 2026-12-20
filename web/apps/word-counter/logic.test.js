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
  assert.equal(r.items[8].value, '4.0 characters');
  assert.throws(() => app.spec.compute({ text: 'a', read: '0', speak: '140' }), /at least 50/);
  assert.throws(() => app.spec.compute({ text: 'a', read: '200', speak: 'fast' }), /valid number/);
});
test('Urdu words with zer/zabar marks stay one word; numbers with , or . are one word', () => {
  // کِتاب has a zer (U+0650), a combining mark: one word, not two
  assert.equal(app.count('یہ کِتاب ہے').words, 3);
  // Hindi matras are marks too: नमस्ते दुनिया = 2 words
  assert.equal(app.count('नमस्ते दुनिया').words, 2);
  // "Rs 1,250.50 and 3.5 kg" = Rs, 1,250.50, and, 3.5, kg
  assert.equal(app.count('Rs 1,250.50 and 3.5 kg').words, 5);
  // but a full stop between words still ends a sentence
  assert.equal(app.count('Price is 3.5 lakh. Call me.').sentences, 2);
});
test('sentences ending inside quotes, CRLF lines and grapheme characters', () => {
  assert.equal(app.count('He said "Stop." Then he left.').sentences, 2);
  const c = app.count('one\r\ntwo\r\n');
  assert.equal(c.lines, 2); // a final newline does not add an empty line
  assert.equal(c.chars, 8); // o n e \n t w o \n, CR not counted separately
  assert.equal(app.count('👍🏽').chars, 1); // thumbs up + skin tone = 1 visible character
  assert.equal(app.count('👨‍👩‍👧').chars, 1); // family emoji joined by ZWJ
});
test('blank speed uses the default; hex, words and too-slow speeds are refused', () => {
  const r = app.spec.compute({ text: 'word '.repeat(230), read: '', speak: '' });
  assert.equal(r.items[6].value, '1 min 0 sec'); // 230 / 230
  assert.equal(r.items[7].value, '1 min 39 sec'); // 230 / 140 min = 98.6 s
  assert.throws(() => app.spec.compute({ text: 'a', read: '0xE6', speak: '140' }), /valid number/);
  assert.throws(() => app.spec.compute({ text: 'a', read: '230', speak: '600' }), /at most 500/);
});
