const test = require('node:test');
const assert = require('node:assert/strict');
const { solve } = require('./logic.js');
test('two real roots', () => { assert.deepEqual(solve(1, -3, 2).roots, [1, 2]); });
test('double root', () => { const r = solve(1, 2, 1); assert.equal(r.kind, 'double'); assert.deepEqual(r.roots, [-1]); });
test('complex', () => { const r = solve(1, 2, 5); assert.equal(r.kind, 'complex'); assert.equal(r.re, -1); assert.equal(r.im, 2); });
test('linear and degenerate', () => { assert.deepEqual(solve(0, 2, -4).roots, [2]); assert.equal(solve(0, 0, 1).kind, 'none'); assert.equal(solve(0, 0, 0).kind, 'all'); });
test('stable for tiny root', () => { const r = solve(1, -1e8, 1); assert.ok(Math.abs(r.roots[0] - 1e-8) < 1e-15); });
test('b = 0', () => { assert.deepEqual(solve(1, 0, -4).roots, [-2, 2]); });
test('compute shows roots, vertex and discriminant for x² - 3x + 2', () => {
  const { spec } = require('./logic.js');
  const r = spec.compute({ a: '1', b: '-3', c: '2' });
  assert.equal(r.items[0].value, '1 and 2');
  assert.equal(r.items[1].value, '(1.5, -0.25)');
  assert.equal(r.items[3].value, '1');
});
test('rejects bad and overflowing coefficients', () => {
  const { spec } = require('./logic.js');
  assert.throws(() => spec.compute({ a: 'x', b: '1', c: '1' }), /valid number/);
  assert.throws(() => spec.compute({ a: '1', b: '1e200', c: '1' }), /too large/);
});
test('re-audit: tiny coefficients keep two roots; rounding noise is still a repeated root', () => {
  // 1e-6·x² − 1e-14 = 0 → x² = 1e-8 → x = ±1e-4 (was wrongly a double root at 0)
  const r = solve(1e-6, 0, -1e-14);
  assert.equal(r.kind, 'real');
  assert.ok(Math.abs(r.roots[0] + 1e-4) < 1e-16 && Math.abs(r.roots[1] - 1e-4) < 1e-16);
  // x² + 0.2x + 0.01 = (x + 0.1)², but 0.2² − 0.04 is 6.9e-18 in floating point
  const d = solve(1, 0.2, 0.01);
  assert.equal(d.kind, 'double');
  assert.ok(Math.abs(d.roots[0] + 0.1) < 1e-15);
});
test('re-audit: −2x² + 4x − 10 by hand, with bracketed negatives in the working', () => {
  const { spec } = require('./logic.js');
  // D = 16 − 80 = −64; x = (−4 ± 8i) / −4 = 1 ∓ 2i; vertex (1, −2 + 4 − 10) = (1, −8)
  const r = spec.compute({ a: '-2', b: '4', c: '-10' });
  assert.equal(r.items[0].value, '1 ± 2i');
  assert.equal(r.items[1].value, '(1, -8)');
  assert.equal(r.items[4].value, 'downward (maximum at the vertex)');
  assert.match(r.text, /4² − 4×\(-2\)×\(-10\) = -64/);
  assert.match(spec.compute({ a: '1', b: '-3', c: '2' }).text, /\(-3\)² − 4×1×2 = 1/);
  assert.match(spec.compute({ a: '0', b: '2', c: '-4' }).text, /2x − 4 = 0/);
  assert.throws(() => spec.compute({ a: '1', b: '', c: '1' }), /valid number/);
});
