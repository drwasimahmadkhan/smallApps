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

test('negative numbers line up: the minus sign counts towards the padding (re-audit fix)', () => {
  // -2, -1, 0, 1: widest label is "-2", so single digits get one leading space
  assert.equal(number('a\nb\nc\nd', { start: -2, step: 1, sep: '. ', pad: true }), '-2. a\n-1. b\n 0. c\n 1. d');
  // 5 down to -10 in steps of 5: "-10" is three wide
  assert.equal(number('a\nb\nc\nd', { start: 5, step: -5, sep: ' ', pad: true }), '  5 a\n  0 b\n -5 c\n-10 d');
});
test('separators: tab and pipe by hand, and an unknown separator is refused instead of silently changed', () => {
  assert.equal(spec.compute({ text: 'x\ny', start: '7', step: '2', sep: 'tab', pad: false, skipBlank: false }).text, '7\tx\n9\ty');
  const r = spec.compute({ text: 'x\n\ny\n', start: '1', step: '1', sep: 'pipe', pad: true, skipBlank: false });
  assert.equal(r.text, '1 | x\n2 | \n3 | y');
  assert.deepEqual(r.items.map(i => i.value), ['3', '3', '3']);
  assert.throws(() => spec.compute({ text: 'a', start: '1', step: '1', sep: 'constructor' }), /Choose a valid separator/);
  assert.throws(() => spec.compute({ text: 'a', start: 'one', step: '1', sep: 'dot' }), /valid number for Start/);
});
