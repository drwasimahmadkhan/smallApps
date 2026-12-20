const test = require('node:test');
const assert = require('node:assert/strict');
const { apply, spec } = require('./logic.js');

test('SQL list with escaping', () => { assert.equal(apply("a\nO'Brien\n\n", { prefix: '', suffix: '', quote: 'single', join: true, joinWith: ', ', trim: true, skipBlank: true }), "'a', 'O''Brien'"); });
test('prefix and suffix per line', () => { assert.equal(apply('x\ny', { prefix: '- ', suffix: ';', quote: 'none', join: false }), '- x;\n- y;'); });
test('double quotes escape inner quotes', () => { assert.equal(apply('say "hi"', { prefix: '', suffix: '', quote: 'double', join: false }), '"say \\"hi\\""'); });
test('defaults: three codes in one SQL list', () => {
  const r = spec.compute({ text: 'PK-1001\nPK-1002\n\nPK-1003', prefix: '', suffix: '', quote: 'single', join: true, joinWith: ', ', trim: true, skipBlank: true });
  assert.equal(r.text, "'PK-1001', 'PK-1002', 'PK-1003'");
  assert.equal(r.items[0].value, '3');
});
test('a typed \\n separator becomes a line break', () => {
  assert.equal(spec.compute({ text: 'a\nb', prefix: '<', suffix: '>', quote: 'none', join: true, joinWith: '\\n', trim: true, skipBlank: true }).text, '<a>\n<b>');
});
test('rejects empty text and unknown wrapping', () => {
  assert.throws(() => spec.compute({ text: '  ', quote: 'none' }), /Paste some lines/);
  assert.throws(() => spec.compute({ text: 'a', quote: 'backtick' }), /wrap/);
});
test('re-audit: Windows line endings leave no stray \\r, backslashes are escaped inside double quotes', () => {
  assert.equal(apply('a\r\nb\r\n', { prefix: '', suffix: '', quote: 'single', join: true, joinWith: ',', trim: false, skipBlank: false }), "'a','b'");
  assert.equal(apply('C:\\temp "x"', { prefix: '', suffix: '', quote: 'double', join: false }), '"C:\\\\temp \\"x\\""');
});
test('re-audit: output line count follows the real result', () => {
  const o = { text: 'a\nb\nc', prefix: '', suffix: '', quote: 'none', trim: true, skipBlank: true };
  assert.equal(spec.compute({ ...o, join: true, joinWith: ', ' }).items[2].value, 'one line');
  assert.equal(spec.compute({ ...o, join: true, joinWith: ',\\n' }).items[2].value, '3 lines');
  assert.equal(spec.compute({ ...o, join: false, joinWith: '' }).items[2].value, '3 lines');
  assert.equal(spec.compute({ ...o, join: false, joinWith: '' }).items[1].value, '5');
});
