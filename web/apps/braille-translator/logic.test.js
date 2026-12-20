const test = require('node:test');
const assert = require('node:assert/strict');
const { translate, cell, spec } = require('./logic.js');
// Expected cells worked out from the dot numbers: U+2800 + dot1 1, dot2 2, dot3 4, dot4 8, dot5 16, dot6 32.
const b = (...hex) => String.fromCharCode(...hex.map(h => 0x2800 + h));

test('letters: a b c, w and x y z from the UEB alphabet', () => {
  assert.equal(translate('abc').braille, b(0x01, 0x03, 0x09)); // a=1, b=12, c=14
  assert.equal(translate('w').braille, b(0x3A)); // w = 2456 = 2+8+16+32
  assert.equal(translate('xyz').braille, b(0x2D, 0x3D, 0x35)); // 1346, 13456, 1356
  assert.equal(cell('145'), '⠙'); // d
});

test('capital letter, capitalised word, capitals end and capitals passage', () => {
  assert.equal(translate('Hello').braille, b(0x20, 0x13, 0x11, 0x07, 0x07, 0x15)); // dot 6 then h e l l o
  assert.equal(translate('NASA').braille, b(0x20, 0x20, 0x1D, 0x01, 0x0E, 0x01));
  assert.equal(translate('PDFs').braille, b(0x20, 0x20, 0x0F, 0x19, 0x0B, 0x20, 0x04, 0x0E)); // capitals end (6-3) before s
  assert.equal(translate('I AM VERY HAPPY').braille,
    b(0x20, 0x20, 0x20, 0x0A) + ' ' + b(0x01, 0x0D) + ' ' + b(0x27, 0x11, 0x17, 0x3D) + ' ' + b(0x13, 0x01, 0x0F, 0x0F, 0x3D, 0x20, 0x04));
});

test('numbers: numeric indicator, decimals, digit groups and the grade 1 indicator', () => {
  assert.equal(translate('123').braille, b(0x3C, 0x01, 0x03, 0x09)); // 3456 then a b c
  assert.equal(translate('3.5').braille, b(0x3C, 0x09, 0x32, 0x11)); // decimal point 256
  assert.equal(translate('1,000').braille, b(0x3C, 0x01, 0x02, 0x1A, 0x1A, 0x1A)); // 0 = j
  assert.equal(translate('3d').braille, b(0x3C, 0x09, 0x30, 0x19)); // d could be read as 4: grade 1 indicator 56
  assert.equal(translate('4th').braille, b(0x3C, 0x19, 0x1E, 0x13)); // t is not a-j: no indicator
  assert.equal(translate('3D').braille, b(0x3C, 0x09, 0x20, 0x19)); // the capital sign ends the number
});

test('punctuation, quotes and apostrophes', () => {
  assert.equal(translate('Hi, Ali!').braille, b(0x20, 0x13, 0x0A, 0x02) + ' ' + b(0x20, 0x01, 0x07, 0x0A, 0x16));
  assert.equal(translate('"ok" (no)').braille, b(0x26, 0x15, 0x05, 0x34) + ' ' + b(0x10, 0x23, 0x1D, 0x15, 0x10, 0x1C));
  assert.equal(translate('don’t').braille, b(0x19, 0x15, 0x1D, 0x04, 0x1E));
  const r = translate('café');
  assert.equal(r.braille, b(0x09, 0x01, 0x0B) + 'é');
  assert.deepEqual(r.unknown, ['é']);
});

test('form: blank cells for spaces and a list of the cells used', () => {
  const r = spec.compute({ text: 'Hi 5', space: 'blank', table: true });
  assert.equal(r.text, b(0x20, 0x13, 0x0A, 0x00, 0x3C, 0x11));
  assert.equal(r.items[1].value, '5'); // the blank cell between words is not counted
  assert.deepEqual(r.table.rows.find(x => x[0] === '⠼'), ['⠼', '3456']);
  assert.equal(r.items[2].value, 'capital, number follows');
});

test('refuses empty text and text with nothing to translate', () => {
  assert.throws(() => spec.compute({ text: '  ', space: 'blank', table: true }), /Type some text/);
  assert.throws(() => spec.compute({ text: 'سلام', space: 'blank', table: true }), /None of these characters/);
  assert.throws(() => spec.compute({ text: 'x'.repeat(20001), space: 'blank', table: true }), /under 20,000/);
});
