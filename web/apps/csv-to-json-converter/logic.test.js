const test = require('node:test');
const assert = require('node:assert/strict');
const { convert, detect, extraCells, spec } = require('./logic.js');

test('quoted commas and types (leading zeros kept as text)', () => {
  const d = convert('name,age,ok\n"Khan, Sara",29,true\nAli,007,', { types: true });
  assert.deepEqual(d, [{ name: 'Khan, Sara', age: 29, ok: true }, { name: 'Ali', age: '007', ok: null }]);
});
test('semicolon and tab detected, nested keys', () => {
  assert.equal(detect('a;b\n1;2'), ';');
  assert.equal(detect('a\tb\n1\t2'), '\t');
  assert.deepEqual(convert('a.b;c\n1;2', { nested: true }), [{ a: { b: '1' }, c: '2' }]);
});
test('defaults convert to two typed objects', () => {
  const r = spec.compute({ csv: 'name,age,city,active\nAli,34,Lahore,true\n"Khan, Sara",29,Karachi,false', delimiter: 'auto', types: true, nested: false });
  assert.equal(r.items[0].value, '2');
  assert.deepEqual(JSON.parse(r.text)[1], { name: 'Khan, Sara', age: 29, city: 'Karachi', active: false });
});
test('long digit strings stay text, quotes and line breaks inside fields', () => {
  assert.equal(convert('id\n12345678901234567890', { types: true })[0].id, '12345678901234567890');
  assert.equal(convert('a\n"line1\nline2 ""q"""')[0].a, 'line1\nline2 "q"');
});
test('rows with extra cells are reported', () => {
  assert.equal(extraCells('a,b\n1,2,3\n4,5', {}), 1);
  assert.match(spec.compute({ csv: 'a,b\n1,2,3', delimiter: ',', types: false, nested: false }).note, /1 row has more cells/);
});
test('errors', () => {
  assert.throws(() => convert('a,b'), /header/);
  assert.throws(() => convert('a,a\n1,2'), /twice/);
  assert.throws(() => convert('a\n"open'), /unclosed quote/);
});
