const test = require('node:test');
const assert = require('node:assert/strict');
const { split, wordCount, spec } = require('./logic.js');

test('titles, times and decimals do not end a sentence', () => {
  assert.deepEqual(split('Mr. Khan went to Lahore. He arrived at 3.30 p.m. on Monday! Was it late? Yes.'),
    ['Mr. Khan went to Lahore.', 'He arrived at 3.30 p.m. on Monday!', 'Was it late?', 'Yes.']);
});

test('quotes after the full stop, initialisms, e.g. and ellipses', () => {
  assert.deepEqual(split('He said "Stop." Then he left.'), ['He said "Stop."', 'Then he left.']);
  assert.deepEqual(split('I like fruit, e.g. apples. The U.S. Army came.'), ['I like fruit, e.g. apples.', 'The U.S. Army came.']);
  assert.deepEqual(split('Wait... What?! Visit example.com today.'), ['Wait...', 'What?!', 'Visit example.com today.']);
  assert.deepEqual(split('J. K. Rowling wrote it.'), ['J. K. Rowling wrote it.']);
  assert.deepEqual(split('See No. 5 on p. 12 now. The answer was no. We left.'), ['See No. 5 on p. 12 now.', 'The answer was no.', 'We left.']);
});

test('Urdu full stop and question mark', () => {
  assert.deepEqual(split('یہ کتاب ہے۔ وہ قلم ہے۔ کیا یہ آپ کا ہے؟'), ['یہ کتاب ہے۔', 'وہ قلم ہے۔', 'کیا یہ آپ کا ہے؟']);
});

test('line breaks, blank lines and extra abbreviations', () => {
  assert.deepEqual(split('First line\nsecond part. Next.'), ['First line second part.', 'Next.']);
  assert.deepEqual(split('First line\nsecond part. Next.', { keepLines: true }), ['First line', 'second part.', 'Next.']);
  assert.deepEqual(split('Para one\n\nPara two'), ['Para one', 'Para two']);
  assert.deepEqual(split('Ends here.   '), ['Ends here.']);
  assert.deepEqual(split('Mohd. Ali came.'), ['Mohd.', 'Ali came.']);
  assert.deepEqual(split('Mohd. Ali came.', { extra: ['Mohd'] }), ['Mohd. Ali came.']);
});

test('defaults: five sentences with word counts', () => {
  const r = spec.compute({ text: 'Dr. Ayesha Khan reached Lahore at 3.30 p.m. on Monday. Was the train late? No! It left Karachi on time.\nیہ کتاب اچھی ہے۔ کیا آپ نے پڑھی؟', keepLines: false, extra: '', numbered: true });
  assert.equal(r.items[0].value, '6');
  assert.deepEqual(r.table.rows.map(x => x[1]), [10, 4, 1, 5, 4, 4]); // 3.30 and p.m count as one word each
  assert.equal(r.text.split('\n')[1], '2. Was the train late?');
  assert.equal(wordCount("It's 3.5 km"), 3);
});

test('refuses empty text and odd abbreviations', () => {
  assert.throws(() => spec.compute({ text: '  ', keepLines: false, extra: '' }), /Type or paste some text/);
  assert.throws(() => spec.compute({ text: 'Hi.', keepLines: false, extra: 'Mohd, 123' }), /not an abbreviation/);
  assert.throws(() => spec.compute({ text: 'x'.repeat(500001), keepLines: false, extra: '' }), /too long/);
});
