const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ text: '', read: '238', speak: '150', skip: true }, o));

test('syllables by the vowel-group rule', () => {
  const s = w => app.syllables(w);
  assert.deepEqual(['the', 'cat', 'make', 'jumped', 'wanted', 'simple', 'tables', 'boxes', 'beautiful', 'reading', 'yellow'].map(s), [1, 1, 1, 1, 2, 2, 2, 2, 3, 2, 2]);
});
test('Flesch by hand: "The cat sat on the mat." = 206.835 − 1.015 x 6 − 84.6 x 1 = 116.1, grade 2.34 + 11.8 − 15.59 < 1', () => {
  const r = run({ text: 'The cat sat on the mat.' });
  assert.equal(r.items[7].value, '116.1: very easy');
  assert.equal(r.items[8].value, 'below grade 1');
});
test('Flesch by hand: 9 words, 13 syllables, 2 sentences: ease 80.1, grade 3.2', () => {
  // Reading 2, is 1, a 1, beautiful 3, habit 2 | It 1, helps 1, you 1, think 1
  const r = run({ text: 'Reading is a beautiful habit. It helps you think.' });
  assert.equal(r.items[0].value, '9 (9 different, 100%)');
  assert.equal(r.items[2].value, '2 sentences, 1 paragraph');
  assert.equal(r.items[3].value, '4.5 words');
  assert.equal(r.items[7].value, '80.1: easy');
  assert.equal(r.items[8].value, 'grade 3.2');
  assert.equal(r.items[9].value, '5 words: "Reading is a beautiful habit"');
});
test('times, top words and charts: 476 words read at 238 a minute take 2 minutes', () => {
  const r = run({ text: Array(119).fill('chai chai cake biscuit.').join(' ') });
  assert.equal(r.items[5].value, '2 min 0 sec');
  assert.equal(r.items[6].value, '3 min 10 sec'); // 476 / 150 = 3.173 min = 190 sec
  assert.deepEqual(r.table.rows[0], [1, 'chai', 238, '50.0%']);
  assert.deepEqual(r.bars[0], { label: 'Sentences of 1-10 words', value: 100, max: 100, display: '119 (100%)' });
  assert.equal(r.bars.find(b => b.label === '"chai"').display, '238 times');
});
test('Urdu text: counted, common words left out of the top list, no English formula', () => {
  const r = run({ text: 'یہ ایک اچھا دن ہے۔ ہم بازار گئے۔' });
  assert.equal(r.items[0].value, '8 (8 different, 100%)');
  assert.equal(r.items[2].value, '2 sentences, 1 paragraph');
  assert.equal(r.items[7].value, 'Only for English text');
  assert.deepEqual(r.table.rows.map(x => x[1]).sort(), ['اچھا', 'بازار', 'دن', 'ہم', 'گئے'].sort());
  assert.equal(run({ text: 'یہ ایک اچھا دن ہے۔', skip: false }).table.rows.length, 5);
});
test('refuses empty text and silly speeds with a friendly message', () => {
  assert.throws(() => run({ text: '   ' }), /Paste or type some text/);
  assert.throws(() => run({ text: '!!! ...' }), /Paste or type some text/);
  assert.throws(() => run({ text: 'hi', read: 'fast' }), /valid number for Reading speed/);
  assert.throws(() => run({ text: 'hi', read: '10' }), /at least 50/);
  assert.throws(() => run({ text: 'hi', speak: '1e9' }), /at most 400/);
  assert.throws(() => run({ text: 'x'.repeat(1000001) }), /too long/);
});
