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
