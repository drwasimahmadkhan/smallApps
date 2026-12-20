const test = require('node:test');
const assert = require('node:assert/strict');
const { split, splitLine, tsv, spec } = require('./logic.js');
const cells = (line, delim, o) => splitLine(line, delim, Object.assign({ quotes: true, trim: true, max: 0 }, o)).cells;

test('defaults: four columns, quoted city kept together', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  assert.deepEqual(r.table.columns, ['Name', 'City', 'Phone', 'Amount']);
  assert.deepEqual(r.table.rows[1], ['Bilal Ahmed', 'Karachi, Sindh', '0321-7654321', '1800']);
  assert.equal(r.items[0].value, '3');
  assert.equal(r.text.split('\n')[2], 'Bilal Ahmed,"Karachi, Sindh",0321-7654321,1800');
});

test('quotes on and off, doubled quotes inside', () => {
  assert.deepEqual(cells('a,"b,c",d', ','), ['a', 'b,c', 'd']);
  assert.deepEqual(cells('a,"b,c",d', ',', { quotes: false }), ['a', '"b', 'c"', 'd']);
  assert.deepEqual(cells('"say ""hi""",x', ','), ['say "hi"', 'x']);
  assert.deepEqual(cells('5" screen,x', ','), ['5" screen', 'x']); // a quote in the middle is just a character
});

test('other separators: multi-character, spaces, tab, and split at most N', () => {
  assert.deepEqual(cells('Pakistan - Islamabad - PKR', ' - '), ['Pakistan', 'Islamabad', 'PKR']);
  assert.deepEqual(cells('  a   b c ', 'space'), ['a', 'b', 'c']);
  assert.deepEqual(cells('x\ty\t', '\t'), ['x', 'y', '']);
  assert.deepEqual(cells('time: 10:30: late', ':', { max: 1 }), ['time', '10:30: late']);
  assert.deepEqual(cells(' a , b ', ',', { trim: false }), [' a ', ' b ']);
  const r = split('k1=v1\nk2=v=2', { delimiter: 'custom', custom: '=', max: '1', trim: true, quotes: true });
  assert.deepEqual(r.rows, [['k1', 'v1'], ['k2', 'v=2']]);
});

test('ragged rows are padded and blank lines skipped', () => {
  const r = split('a,b,c\n\n1,2\n3,4,5', { delimiter: 'comma', header: true, trim: true, quotes: true });
  assert.deepEqual(r.rows, [['1', '2', ''], ['3', '4', '5']]);
  assert.equal(r.short, 1);
  assert.equal(r.blank, 1);
  assert.equal(tsv(['x', 'y'], [['a\tb', 'c']]), 'x\ty\n"a\tb"\tc');
});

test('refuses empty text, missing separator and bad limits with friendly messages', () => {
  assert.throws(() => split('  ', { delimiter: 'comma' }), /Paste some text/);
  assert.throws(() => split('a', { delimiter: 'custom', custom: '' }), /Type the separator/);
  assert.throws(() => split('a', { delimiter: 'comma', max: 'two' }), /whole number/);
  assert.throws(() => split('a', { delimiter: 'comma', max: '0' }), /at least 1/);
  assert.throws(() => split('ok\n"open, never closed', { delimiter: 'comma', quotes: true }), /Line 2 has a quote that is not closed/);
});
