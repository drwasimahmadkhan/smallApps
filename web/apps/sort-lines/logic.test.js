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

test('re-audit: descending keeps equal lines in their original order; lines with no number stay last', () => {
  assert.deepEqual(sortLines('ab\ncd\nefg', 'len', { descending: true }), ['efg', 'ab', 'cd']);
  assert.deepEqual(sortLines('none\n5 a\n40 b', 'num', { descending: true }), ['40 b', '5 a', 'none']);
});
test('re-audit: the number in a line by hand: a hyphen between words is not a minus; odd commas are not grouping', () => {
  assert.deepEqual(sortLines('Room A-12\nRoom B-3\nItem 1,2,3\nRs 1,25,000\nRs 99,000', 'num'), ['Item 1,2,3', 'Room B-3', 'Room A-12', 'Rs 99,000', 'Rs 1,25,000']);
});
test('re-audit: names of built-in object keys are refused as sort orders', () => {
  assert.throws(() => sortLines('b\na', 'constructor'), /valid sort order/);
  assert.throws(() => sortLines('b\na', 'toString'), /valid sort order/);
});
