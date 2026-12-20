const test = require('node:test');
const assert = require('node:assert/strict');
const { analyse, splitLines, indentColumns, spec } = require('./logic.js');

test('marks spaces, tabs and each line ending', () => {
  const r = analyse('a \tb  \n\tc\r\n  d', 4);
  assert.equal(r.marked, 'a·→b··␊\n→c␍␊\n··d');
  assert.equal(r.counts.spaces, 5); // 1 + 2 on line 1, 2 on line 3
  assert.equal(r.counts.tabs, 2);
  assert.equal(r.style, 'Mixed (1 LF, 1 CRLF)');
  assert.equal(r.counts.trailing, 1);
  assert.deepEqual([r.counts.tabIndent, r.counts.spaceIndent, r.counts.mixedIndent], [1, 1, 0]);
});

test('line by line table: indent in columns and trailing spaces', () => {
  const r = analyse('a \tb  \n\tc\r\n  d', 4);
  assert.deepEqual(r.rows, [
    [1, 'none', '2 trailing', 'LF'],
    [2, '1 tab = 4 columns', 'ok', 'CRLF'],
    [3, '2 spaces = 2 columns', 'ok', 'none (last line)']
  ]);
});

test('tab stops: a space then a tab reaches the next tab stop', () => {
  assert.equal(indentColumns(' \t', 4), 4);
  assert.equal(indentColumns('\t \t', 4), 8);
  assert.equal(indentColumns(' \t', 8), 8);
  assert.equal(indentColumns('  ', 4), 2);
});

test('Windows, old Mac and no-break spaces are recognised', () => {
  assert.equal(analyse('x\r\ny\r\n', 4).style, 'CRLF (Windows)');
  assert.equal(analyse('x\ry', 4).style, 'CR (old Mac)');
  assert.equal(splitLines('x\ny\n').length, 2); // a final line break does not add an empty line
  const r = analyse('Rs 500 kg', 4);
  assert.equal(r.marked, 'Rs⍽500␣kg');
  assert.deepEqual([r.counts.nbsp, r.counts.odd], [1, 1]);
});

test('defaults: mixed indentation line and trailing spaces are found', () => {
  const r = spec.compute({ source: 'text', text: 'def total(items):\n\treturn sum(items)  \n    # four spaces\n \tmixed indent', file: '', tab: '4' });
  assert.equal(r.items[0].value, 'LF (Unix, Linux, macOS)');
  assert.equal(r.items[5].value, '1');
  assert.equal(r.items[6].value, '1 / 1 / 1');
  assert.deepEqual(r.table.rows[2], [4, '1 tab + 1 space = 4 columns', 'tabs and spaces mixed', 'none (last line)']);
});

test('refuses empty text, a missing file and a bad tab width', () => {
  assert.throws(() => spec.compute({ source: 'text', text: '', file: '', tab: '4' }), /Type or paste some text/);
  assert.throws(() => spec.compute({ source: 'file', text: 'x', file: '', tab: '4' }), /Open a text file first/);
  assert.throws(() => spec.compute({ source: 'text', text: 'x', file: '', tab: 'four' }), /valid number for Tab width/);
  assert.throws(() => spec.compute({ source: 'text', text: 'x', file: '', tab: '0' }), /at least 1/);
  assert.throws(() => spec.compute({ source: 'text', text: 'x', file: '', tab: '2.5' }), /whole number/);
});
