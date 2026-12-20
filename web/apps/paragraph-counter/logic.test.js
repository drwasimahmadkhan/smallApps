const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, sentences, paragraphs } = require('./logic.js');
const run = o => spec.compute(Object.assign({ text: '', split: 'blank', longAt: '25', longPar: '6' }, o));
const TEXT = 'The bus was late. We waited for an hour!\n\nDr. Ali arrived. Was it 3.5 hours?\n\n  \nThanks';

test('3 paragraphs, 5 sentences, 17 words: average 3.4 words per sentence (counted by hand)', () => {
  const r = run({ text: TEXT });
  assert.equal(r.items[0].value, '3');
  assert.equal(r.items[1].value, '5');
  assert.equal(r.items[2].value, '17');            // 4 + 5, 3 + 4, 1
  assert.equal(r.items[3].value, '3.4 words');
  assert.equal(r.items[4].value, '1.7 sentences, 5.7 words'); // 5/3, 17/3
  assert.deepEqual(r.table.rows[0], [1, 'The bus was late. We waited …', 2, 9, '4.5', '5']);
  assert.deepEqual(r.table.rows[2], [3, 'Thanks', 1, 1, '1', '1']);
});

test('abbreviations, initials, decimals, quotes and Urdu marks', () => {
  assert.deepEqual(sentences('Dr. Ali met Mr. Khan at 9 a.m. today. It cost Rs 2.5 lakh.'), ['Dr. Ali met Mr. Khan at 9 a.m. today.', 'It cost Rs 2.5 lakh.']);
  assert.deepEqual(sentences('A. Khan signed. "Really?" she asked.'), ['A. Khan signed.', '"Really?"', 'she asked.']);
  assert.equal(sentences('یہ کتاب اچھی ہے۔ کیا آپ نے پڑھی؟').length, 2);
  assert.equal(sentences('Wait... what?!').length, 2);
  assert.deepEqual(sentences('The answer is no. See No. 5 on p. 12 now.'), ['The answer is no.', 'See No. 5 on p. 12 now.']);
});

test('paragraph splitting: blank lines (with spaces) or every line break; CRLF too', () => {
  assert.equal(paragraphs('a\nb\n\nc', false).length, 2);
  assert.equal(paragraphs('a\nb\n\nc', true).length, 3);
  assert.equal(paragraphs('a\r\n\r\nb', false).length, 2);
  assert.equal(paragraphs('---\n\n***', false).length, 0); // no words
});

test('long sentences and paragraphs are flagged at the chosen limits', () => {
  const long = 'one two three four five six seven. Short one.';
  const r = run({ text: long, longAt: '5', longPar: '1' });
  assert.equal(r.items[5].label, 'Sentences over 5 words');
  assert.equal(r.items[5].value, '1');
  assert.equal(r.items[6].value, '1');
  assert.equal(r.table.rows[0][5], '7 (long)');
});

test('refuses empty text and bad limits', () => {
  assert.throws(() => run({ text: '   \n\n ' }), /at least one word/);
  assert.throws(() => run({ text: 'Hi.', longAt: 'many' }), /valid number/);
  assert.throws(() => run({ text: 'Hi.', longAt: '2' }), /at least 5/);
  assert.throws(() => run({ text: 'Hi.', longPar: '1.5' }), /whole number/);
  assert.throws(() => run({ text: 'Hi.', split: 'toString' }), /where paragraphs start/);
});
