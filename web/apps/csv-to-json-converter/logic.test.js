const test = require('node:test');
const assert = require('node:assert/strict');
const { convert, detect } = require('./logic.js');
test('quoted commas and types', () => {
  const d = convert('name,age,ok\n"Khan, Sara",29,true\nAli,007,', { types: true });
  assert.deepEqual(d, [{ name: 'Khan, Sara', age: 29, ok: true }, { name: 'Ali', age: '007', ok: null }]);
});
test('semicolon detected, nested', () => { assert.equal(detect('a;b\n1;2'), ';'); assert.deepEqual(convert('a.b;c\n1;2', { nested: true }), [{ a: { b: '1' }, c: '2' }]); });
test('errors', () => { assert.throws(() => convert('a,b'), /header/); assert.throws(() => convert('a,a\n1,2'), /twice/); });
test('long digit strings stay text', () => { assert.equal(convert('id\n12345678901234567890', { types: true })[0].id, '12345678901234567890'); });
