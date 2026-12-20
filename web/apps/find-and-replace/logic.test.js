const test = require('node:test');
const assert = require('node:assert/strict');
const { replaceAll, parsePairs } = require('./logic.js');
test('plain text with special chars', () => { const r = replaceAll('a.b a.b', [['a.b', '$1']], {}); assert.equal(r.text, '$1 $1'); assert.equal(r.counts[0][2], 2); });
test('regex groups', () => { assert.equal(replaceAll('ORD-12 ORD-7', [['ORD-(\\d+)', '#$1']], { regex: true, matchCase: true }).text, '#12 #7'); });
test('whole words and case', () => { assert.equal(replaceAll('cat Cat category', [['cat', 'dog']], { whole: true }).text, 'dog dog category'); assert.equal(replaceAll('cat Cat', [['cat', 'dog']], { matchCase: true }).text, 'dog Cat'); });
test('unicode whole word', () => { assert.equal(replaceAll('کتاب کتابیں', [['کتاب', 'book']], { whole: true }).text, 'book کتابیں'); });
test('pairs parsing and errors', () => { assert.deepEqual(parsePairs('a => b\n\nx=>'), [['a', 'b'], ['x', '']]); assert.throws(() => parsePairs('nope'), /find => replace/); assert.throws(() => replaceAll('x', [['(', 'y']], { regex: true }), /not a valid/); });
test('a missing group number is kept as typed, not the whole text', () => {
  assert.equal(replaceAll('ab', [['(a)', '[$1$3]']], { regex: true, matchCase: true }).text, '[a$3]b');
  assert.equal(replaceAll('a', [['a', '$$5']], { regex: true, matchCase: true }).text, '$5');
});
test('defaults: Customer and two order numbers replaced', () => {
  const { spec } = require('./logic.js');
  const r = spec.compute({ text: 'Dear Customer,\nYour order ORD-1042 ships today. Order ORD-1043 ships tomorrow.', pairs: 'Customer => Ayesha\nORD-(\\d+) => #$1', regex: true, matchCase: true, whole: false });
  assert.equal(r.text, 'Dear Ayesha,\nYour order #1042 ships today. Order #1043 ships tomorrow.');
  assert.deepEqual(r.items.map(i => i.value).slice(0, 2), ['3', '2']);
  assert.throws(() => spec.compute({ text: 'x', pairs: '  ' }), /at least one pair/);
});
test('re-audit: errors name the real line, counting blank lines', () => {
  assert.throws(() => parsePairs('a => b\n\nnope'), /Line 3:/);
});
test('re-audit: $10 with only one group is group 1 then "0", as String.replace does', () => {
  assert.equal(replaceAll('a7', [['a(\\d)', '<$10>']], { regex: true, matchCase: true }).text, 'a7'.replace(/a(\d)/g, '<$10>'));
  assert.equal(replaceAll('a7', [['a(\\d)', '<$10>']], { regex: true, matchCase: true }).text, '<70>');
});
test('re-audit: empty text is refused with a friendly message', () => {
  const { spec } = require('./logic.js');
  assert.throws(() => spec.compute({ text: '', pairs: 'a => b' }), /Paste the text/);
});
