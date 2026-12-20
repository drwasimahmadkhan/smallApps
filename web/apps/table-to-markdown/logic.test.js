const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, detect, isNumber } = require('./logic.js');
const run = o => spec.compute(Object.assign({ text: '', delim: 'auto', header: true, nums: true }, o));

test('spreadsheet rows (tabs) become a padded table with the number column right-aligned', () => {
  const r = run({ text: 'Name\tQty\nTea\t2\nCoffee\t10' });
  assert.equal(r.text, '| Name   | Qty |\n| ------ | --: |\n| Tea    |   2 |\n| Coffee |  10 |\n');
  assert.equal(r.items[0].value, '2');
  assert.equal(r.items[1].value, '2');
  assert.equal(r.items[2].value, 'Tab (Excel, Google Sheets)');
});

test('psql and MySQL result boxes: borders dropped, cells kept', () => {
  const psql = ' id | name\n----+-------\n  1 | Ali\n  2 | Sara\n(2 rows)';
  const r = run({ text: psql });
  assert.equal(r.text, '|  id | name |\n| --: | ---- |\n|   1 | Ali  |\n|   2 | Sara |\n');
  const mysql = '+----+------+\n| id | city |\n+----+------+\n|  7 | Lahore |\n+----+------+\n1 row in set (0.00 sec)';
  const m = run({ text: mysql });
  assert.equal(m.items[2].value, 'Pipe | (Markdown, psql, MySQL)');
  assert.deepEqual(m.table.rows, [['7', 'Lahore']]);
});

test('CSV with quotes, semicolons, terminal columns, no header and pipes in cells', () => {
  assert.deepEqual(run({ text: 'a,b\n"x, y",2' }).table.rows, [['x, y', '2']]);
  assert.equal(detect(['a;b;c', '1,5;2;3']), 'semicolon');
  const t = run({ text: 'NAME     STATUS    AGE\nweb-1    Running   5d\napi      Pending   10m' });
  assert.deepEqual(t.table.columns, ['NAME', 'STATUS', 'AGE']);
  assert.deepEqual(t.table.rows[1], ['api', 'Pending', '10m']);
  const n = run({ text: 'x\ty', header: false });
  assert.equal(n.text, '| Column 1 | Column 2 |\n| -------- | -------- |\n| x        | y        |\n');
  assert.match(run({ text: 'a\tb\nyes|no\t1' }).text, /\| yes\\\|no \|/);
});

test('short rows are padded; mixed text columns stay left-aligned; number detection', () => {
  const r = run({ text: 'A\tB\tC\n1\n2\tx\t3' });
  assert.deepEqual(r.table.rows, [['1', '', ''], ['2', 'x', '3']]);
  assert.match(r.text.split('\n')[1], /^\| --: \| --- \| --: \|$/);
  assert.ok(isNumber('Rs 1,250.50') && isNumber('-3.5') && isNumber('45%') && isNumber('(200)'));
  assert.ok(!isNumber('12a') && !isNumber('1,2,3,4') && !isNumber('0x10'));
});

test('refuses empty input, border-only input and an unknown delimiter', () => {
  assert.throws(() => run({ text: '  \n ' }), /Paste some rows/);
  assert.throws(() => run({ text: '+----+\n+----+' }), /No table rows/);
  assert.throws(() => run({ text: 'a,b', delim: 'constructor' }), /Choose a delimiter/);
});
