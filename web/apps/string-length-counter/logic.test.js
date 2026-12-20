const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, measure, utf8Bytes } = require('./logic.js');
const run = o => spec.compute(Object.assign({ text: '', limit: '', unit: 'utf8', trim: false }, o));

test('héllo + line break + emoji: 7 characters, 8 UTF-16 units, 11 UTF-8 bytes, 2 lines', () => {
  const m = measure('héllo\n😀');
  assert.equal(m.graphemes, 7);
  assert.equal(m.codePoints, 7);
  assert.equal(m.utf16, 8);           // 😀 is a surrogate pair
  assert.equal(m.utf8, 11);           // h1 é2 l1 l1 o1 \n1 😀4
  assert.equal(m.utf16Bytes, 16);
  assert.equal(m.lines, 2);
  assert.equal(m.longest, 5);
});

test('emoji with skin tone is one character but 2 code points and 8 bytes; Urdu letters are 2 bytes each', () => {
  const w = measure('👋🏽');
  assert.deepEqual([w.graphemes, w.codePoints, w.utf16, w.utf8], [1, 2, 4, 8]);
  assert.equal(utf8Bytes('سلام'), 8);
  assert.equal(utf8Bytes('€'), 3);
  assert.equal(utf8Bytes('\uD800'), 3); // lone surrogate encodes as U+FFFD
});

test('lines and line breaks: a final line break is not a new line; CRLF is one break', () => {
  assert.deepEqual([measure('a\n').lines, measure('a\n').breaks], [1, 1]);
  assert.deepEqual([measure('a\r\nb').lines, measure('a\r\nb').breaks, measure('a\r\nb').graphemes, measure('a\r\nb').codePoints], [2, 1, 3, 4]);
  assert.deepEqual([measure('').lines, measure('').utf8], [0, 0]);
  assert.equal(measure('\n\n').lines, 2); // two empty lines
  const r = run({ text: '' });
  assert.equal(r.items[6].value, '—');
});

test('limit check in the chosen unit, and trimming', () => {
  const r = run({ text: 'hello', limit: '3', unit: 'utf8' });
  assert.deepEqual(r.items[0], { label: 'Limit 3 UTF-8 bytes', value: 'Too long by 2' });
  assert.equal(run({ text: 'سلام', limit: '4', unit: 'codePoints' }).items[0].value, 'Fits, 0 to spare');
  assert.equal(run({ text: 'سلام', limit: '4', unit: 'utf8' }).items[0].value, 'Too long by 4');
  assert.equal(run({ text: '  hi \n', trim: true }).items[0].value, '2');
  assert.equal(run({ text: 'a b\tc' }).table.rows[2][1], '3');
});

test('refuses a bad limit and an unknown unit', () => {
  assert.throws(() => run({ text: 'x', limit: 'ten' }), /whole number/);
  assert.throws(() => run({ text: 'x', limit: '2.5' }), /whole number/);
  assert.throws(() => run({ text: 'x', limit: '0' }), /at least 1/);
  assert.throws(() => run({ text: 'x', limit: '10', unit: 'toString' }), /how the limit is counted/);
});
