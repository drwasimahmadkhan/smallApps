const test = require('node:test');
const assert = require('node:assert/strict');
const { dedupe } = require('./logic.js');
test('keeps first copy in order', () => { assert.deepEqual(dedupe('b\na\nb\nc\na').lines, ['b', 'a', 'c']); });
test('case and spaces', () => {
  const r = dedupe('Apple\n apple \nAPPLE', { ignoreCase: true, trim: true });
  assert.deepEqual(r.lines, ['Apple']); assert.equal(r.removed, 2);
});
test('case sensitive by default', () => { assert.equal(dedupe('A\na').lines.length, 2); });
test('empty lines', () => { const r = dedupe('a\n\n\nb', { dropEmpty: true }); assert.deepEqual(r.lines, ['a', 'b']); assert.equal(r.empty, 2); });
test('defaults: apple, Banana, cherry with 2 duplicates and 1 empty line removed', () => {
  const { spec } = require('./logic.js');
  const r = spec.compute({ text: 'apple\nBanana\napple\n banana \n\ncherry', ignoreCase: true, trim: true, dropEmpty: true });
  assert.equal(r.text, 'apple\nBanana\ncherry');
  assert.deepEqual(r.items.map(i => i.value), ['3', '2', '1', '6']);
  assert.deepEqual(r.table.rows, [['apple', 2], ['Banana', 2]]);
  assert.throws(() => spec.compute({ text: '  \n ' }), /Paste a list/);
});
test('re-audit: with "remove empty lines" off, blank lines between groups are all kept and not counted as duplicates', () => {
  // a, blank, b, blank, a: the second "a" goes; both blank lines stay
  const r = dedupe('a\n\nb\n\na', { dropEmpty: false });
  assert.deepEqual(r.lines, ['a', '', 'b', '']);
  assert.equal(r.removed, 1);
  assert.equal(r.empty, 0);
  const { spec } = require('./logic.js');
  const big = Array.from({ length: 150 }, (_, i) => `x${i}\nx${i}`).join('\n');
  assert.equal(spec.compute({ text: big, ignoreCase: false, trim: false, dropEmpty: true }).table.caption, 'Lines that were repeated (the 100 most repeated of 150)');
  assert.throws(() => spec.compute({ text: 'x'.repeat(5000001) }), /too long/);
});
