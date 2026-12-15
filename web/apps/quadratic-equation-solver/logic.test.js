const test = require('node:test');
const assert = require('node:assert/strict');
const { solve } = require('./logic.js');
test('two real roots', () => { assert.deepEqual(solve(1, -3, 2).roots, [1, 2]); });
test('double root', () => { const r = solve(1, 2, 1); assert.equal(r.kind, 'double'); assert.deepEqual(r.roots, [-1]); });
test('complex', () => { const r = solve(1, 2, 5); assert.equal(r.kind, 'complex'); assert.equal(r.re, -1); assert.equal(r.im, 2); });
test('linear and degenerate', () => { assert.deepEqual(solve(0, 2, -4).roots, [2]); assert.equal(solve(0, 0, 1).kind, 'none'); assert.equal(solve(0, 0, 0).kind, 'all'); });
test('stable for tiny root', () => { const r = solve(1, -1e8, 1); assert.ok(Math.abs(r.roots[0] - 1e-8) < 1e-15); });
test('b = 0', () => { assert.deepEqual(solve(1, 0, -4).roots, [-2, 2]); });
