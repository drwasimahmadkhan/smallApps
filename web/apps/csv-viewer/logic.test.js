const test = require('node:test');
const assert = require('node:assert/strict');
const { load, detectDelimiter, cellNumber, sortRows, spec } = require('./logic.js');
const defaults = () => { const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value === undefined ? '' : i.value; }); return d; };

test('defaults: expenses sorted by amount, high to low, blank last, with a total', () => {
  const r = spec.compute(defaults());
  assert.deepEqual(r.table.rows.map(x => x[1]), ['Electricity bill', 'Petrol', 'Groceries', 'Internet', 'Lunch', 'Rickshaw']);
  // 4,250 + 6,000 + 8,920.50 + 850 + 2,999 = 23,019.50 over 5 filled rows
  assert.equal(r.items.find(i => i.label === 'Total of Amount (Rs)').value, '23,019.5 across 5 rows');
  assert.equal(r.items[4].value, 'Date: date, Item: text, Category: text, Amount (Rs): number');
  assert.equal(r.items[0].value, '6');
});

test('filter and text sort', () => {
  const r = spec.compute({ ...defaults(), filter: 'bills', sortBy: 'item', order: 'asc' });
  assert.deepEqual(r.table.rows.map(x => x[1]), ['Electricity bill', 'Internet']);
  assert.equal(r.items[0].value, '2 of 6 match "bills"');
  // natural order: item 2 before item 10, case ignored
  const rows = sortRows([['item 10'], ['Item 2'], ['apple']], 0, 'text', false);
  assert.deepEqual(rows.map(x => x[0]), ['apple', 'Item 2', 'item 10']);
});

test('separator detection, quotes and ragged rows', () => {
  assert.equal(detectDelimiter('a;b;"c;d"\n1;2;3'), ';');
  assert.equal(detectDelimiter('name\tcity, country\nAli\tLahore, PK'), '\t');
  assert.equal(detectDelimiter('"a,b,c";d;e;f'), ';'); // commas inside quotes do not count
  assert.equal(detectDelimiter('a;b\n1,5;2,30'), ';'); // decimal commas: only ; appears once on every line
  assert.equal(detectDelimiter('just one column\nvalue'), ',');
  const t = load('a,b,c\n1,2\n4,5,6,7', { header: true });
  assert.deepEqual(t.columns, ['a', 'b', 'c', 'Column 4']);
  assert.deepEqual(t.rows, [['1', '2', '', ''], ['4', '5', '6', '7']]);
  assert.equal(t.ragged, 2);
});

test('numbers: thousands commas and percents count, other text does not', () => {
  assert.equal(cellNumber('1,234.5'), 1234.5);
  assert.equal(cellNumber('-12%'), -12);
  assert.equal(cellNumber('12,34'), null);
  assert.equal(cellNumber('0x1F'), null);
  assert.equal(cellNumber('Rs 50'), null);
  const t = load('n\n10\n9\n100', { header: true });
  assert.deepEqual(sortRows(t.rows, 0, t.types[0], false).map(r => r[0]), ['9', '10', '100']);
});

test('no header row, duplicate names and sorting by column number', () => {
  const t = load('x,x,\n1,2,3', { header: true });
  assert.deepEqual(t.columns, ['x', 'x (2)', 'Column 3']);
  const r = spec.compute({ ...defaults(), csv: 'b,2\na,1', header: false, sortBy: '1', order: 'asc', filter: '' });
  assert.deepEqual(r.table.columns, ['Column 1', 'Column 2']);
  assert.deepEqual(r.table.rows, [['a', '1'], ['b', '2']]);
});

test('refuses empty input, unknown columns and broken quotes with friendly messages', () => {
  assert.throws(() => load('   '), /Paste some CSV/);
  assert.throws(() => spec.compute({ ...defaults(), sortBy: 'Price' }), /no column "Price".*Date, Item/);
  assert.throws(() => spec.compute({ ...defaults(), sortBy: '9' }), /no column "9"/);
  assert.throws(() => load('a,"b\n1,2', { header: true }), /unclosed quote/);
});
test('a file with old Mac line endings (CR only) keeps its rows', () => {
  const t = load('name,qty\rAli,2\rSara,3\r', { delimiter: 'auto', header: true });
  assert.deepEqual(t.columns, ['name', 'qty']);
  assert.deepEqual(t.rows, [['Ali', '2'], ['Sara', '3']]);
  assert.deepEqual(load('a,b\r\n1,2\r\n', { delimiter: 'auto', header: true }).rows, [['1', '2']]);
});
