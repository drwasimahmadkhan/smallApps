const test = require('node:test');
const assert = require('node:assert/strict');
const { parseRows, format, width, spec } = require('./logic.js');
const fmt = (text, o) => format(parseRows(text, (o && o.delim) || 'auto').rows, Object.assign({ style: 'plain', align: 'auto', header: true, gap: '2' }, o)).text;

test('defaults: plain columns, numbers on the right', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  // widths: Item 14 ("Cooking oil 5L"), Qty 3, Price (Rs) 10; two spaces between columns
  assert.equal(r.text, [
    'Item' + ' '.repeat(10) + '  Qty  Price (Rs)',
    '-'.repeat(14) + '  ---  ' + '-'.repeat(10),
    'Tea (950g)' + ' '.repeat(4) + '    2' + '       1,900',
    'Sugar 1kg' + ' '.repeat(5) + '    1' + '         160',
    'Cooking oil 5L' + '    1' + '       2,850'].join('\n'));
  assert.equal(r.items[2].value, 'tabs (found automatically)');
  assert.equal(r.items[3].value, 'left, right, right');
});

test('ASCII grid, box lines and Markdown', () => {
  assert.equal(fmt('a,bb\n1,22', { style: 'ascii' }), '+---+----+\n| a | bb |\n+---+----+\n| 1 | 22 |\n+---+----+');
  assert.equal(fmt('a,bb\n1,22', { style: 'box' }), '┌───┬────┐\n│ a │ bb │\n├───┼────┤\n│ 1 │ 22 │\n└───┴────┘');
  assert.equal(fmt('name,qty\nx|y,5', { style: 'markdown', delim: 'comma' }), '| name | qty |\n| ---- | --: |\n| x\\|y |   5 |');
  assert.equal(fmt('a,b\nc,d', { style: 'markdown', header: false }), '| Column 1 | Column 2 |\n| -------- | -------- |\n| a        | b        |\n| c        | d        |');
});

test('re-formats an existing table and finds the separator', () => {
  const messy = '+--+--+\n| city | pop |\n+--+--+\n| Lahore | 13,004,135 |\n| Multan | 2,215,381 |\n+--+--+';
  assert.deepEqual(parseRows(messy, 'auto').rows, [['city', 'pop'], ['Lahore', '13,004,135'], ['Multan', '2,215,381']]);
  assert.equal(parseRows('| a | b |\n|---|:-:|\n| 1 | 2 |', 'auto').rows.length, 2);
  assert.deepEqual(parseRows('Name    Age\nAli Raza    34', 'auto').rows, [['Name', 'Age'], ['Ali Raza', '34']]);
  assert.deepEqual(parseRows('x;"y;z"', 'semicolon').rows, [['x', 'y;z']]);
});

test('wide characters, centring and alignment choices', () => {
  assert.equal(width('日本'), 4);
  assert.equal(width('é'), 1);                    // e + combining accent
  assert.equal(width('👍'), 2);
  assert.equal(fmt('a,日本\nbb,x', { header: false, gap: '1' }), 'a  日本\nbb x');
  assert.equal(fmt('h\nabcde\nx', { align: 'center', header: false }), '  h\nabcde\n  x');
  assert.equal(fmt('n\n5\n10', { align: 'left', header: false }), 'n\n5\n10');
  assert.equal(fmt('n\n5\n10'), ' n\n--\n 5\n10'); // heading row excluded, so the column is numeric and goes right
});

test('refuses empty input and bad options with friendly messages', () => {
  assert.throws(() => parseRows('  \n ', 'auto'), /Paste some rows/);
  assert.throws(() => fmt('a,b', { gap: 'wide' }), /whole number/);
  assert.throws(() => fmt('a,b', { gap: '0' }), /at least 1/);
  assert.throws(() => fmt('a,b', { style: 'html' }), /table style/);
  assert.throws(() => parseRows('a,b', 'colons'), /separated/);
});
