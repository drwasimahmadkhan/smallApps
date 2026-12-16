const test = require('node:test');
const assert = require('node:assert/strict');
const { number, spec } = require('./logic.js');
test('pads and skips blanks', () => { const s = Array.from({ length: 10 }, (_, i) => 'l' + i).join('\n') + '\n\nend'; const out = number(s, { start: 1, step: 1, sep: '. ', pad: true, skipBlank: true }).split('\n'); assert.equal(out[0], ' 1. l0'); assert.equal(out[10], ''); assert.equal(out[11], '11. end'); });
test('step and start', () => { assert.equal(number('a\nb', { start: 10, step: 10, sep: ') ' }), '10) a\n20) b'); });
test('step zero rejected', () => assert.throws(() => spec.compute({ text: 'a', start: '1', step: '0', sep: 'dot' }), /Step/));
test('defaults: 3 numbered lines, blank kept', () => {
  const r = spec.compute({ text: 'Buy milk\nCall the bank\n\nPay electricity bill', start: '1', step: '1', sep: 'dot', pad: true, skipBlank: true });
  assert.equal(r.text, '1. Buy milk\n2. Call the bank\n\n3. Pay electricity bill');
  assert.deepEqual(r.items.map(i => i.value), ['4', '3', '3']);
  assert.throws(() => spec.compute({ text: 'a', start: '1.5', step: '1', sep: 'dot' }), /whole number/);
  assert.throws(() => spec.compute({ text: '   ', start: '1', step: '1', sep: 'dot' }), /Paste some text/);
});
