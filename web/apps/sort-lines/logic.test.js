const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { sortLines } = require('./logic.js');
test('natural order', () => { assert.deepEqual(sortLines('item10\nitem2\nitem1', 'az'), ['item1', 'item2', 'item10']); });
test('case-insensitive', () => { assert.deepEqual(sortLines('banana\nApple', 'az'), ['Apple', 'banana']); });
test('numeric with commas and negatives', () => { assert.deepEqual(sortLines('1,200 x\n-5 y\n30 z\nnone', 'num'), ['-5 y', '30 z', '1,200 x', 'none']); });
test('length and descending', () => { assert.deepEqual(sortLines('ccc\na\nbb', 'len', { descending: true }), ['ccc', 'bb', 'a']); });
test('shuffle keeps all lines', () => { assert.deepEqual(sortLines('a\nb\nc', 'shuffle', { rand: L.rng(1) }).sort(), ['a', 'b', 'c']); });
test('unique and empty', () => { assert.deepEqual(sortLines('b\n\nb\na', 'az', { unique: true, dropEmpty: true }), ['a', 'b']); });
test('compute reports removed lines and rejects bad modes', () => {
  const { spec } = require('./logic.js');
  const r = spec.compute({ text: 'item10\nitem2\nBanana\napple\nitem1\n', mode: 'az', descending: false, unique: false, dropEmpty: true });
  assert.equal(r.text, 'apple\nBanana\nitem1\nitem2\nitem10');
  assert.equal(r.items[1].value, '1');
  assert.throws(() => sortLines('a', 'zz'), /sort order/);
});
