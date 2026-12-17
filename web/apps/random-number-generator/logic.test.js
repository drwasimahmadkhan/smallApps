const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { spec, draw, below } = require('./logic.js');
const base = { min: '1', max: '100', count: '6', unique: true, sorted: false, seed: '42' };
const run = v => spec.compute(Object.assign({}, base, v));

test('a seeded draw is repeatable, in range, without repeats', () => {
  const a = run({}), b = run({});
  assert.equal(a.text, b.text);
  const nums = a.text.split('\n').map(Number);
  assert.equal(nums.length, 6);
  assert.equal(new Set(nums).size, 6);
  for (const n of nums) assert.ok(Number.isInteger(n) && n >= 1 && n <= 100);
  assert.equal(a.items[1].value, '1 to 100 (100 possible numbers, both ends included)');
  assert.equal(a.items[4].value, '42');
});

test('drawing every number of a range without repeats gives each exactly once', () => {
  const r = run({ min: '-3', max: '3', count: '7', sorted: true });
  assert.equal(r.text, '-3\n-2\n-1\n0\n1\n2\n3');
  assert.equal(r.items[2].value, '0 / 0'); // -3 + ... + 3 = 0
});

test('every value is equally likely: 60,000 rolls of 1..6 each land within 3% of 10,000', () => {
  const counts = [0, 0, 0, 0, 0, 0, 0];
  for (const x of draw(1, 6, 60000, false, L.rng(7))) counts[x]++;
  for (let k = 1; k <= 6; k++) assert.ok(Math.abs(counts[k] - 10000) < 300, `face ${k}: ${counts[k]}`);
  // a huge range uses 53-bit draws and still covers both halves
  const big = draw(0, 999999999999, 2000, true, L.rng(3));
  assert.ok(big.some(x => x > 5e11) && big.some(x => x < 5e11));
  assert.equal(new Set(big).size, 2000);
});

test('below() never returns n or more, even when n is 1', () => {
  const rand = L.rng(1);
  for (let i = 0; i < 100; i++) assert.equal(below(rand, 1), 0);
  assert.ok(draw(5, 5, 3, false, rand).every(x => x === 5));
});

test('refuses impossible or unreadable requests with a friendly message', () => {
  assert.throws(() => run({ count: '101' }), /only 100 whole numbers from 1 to 100/);
  assert.throws(() => run({ min: '10', max: '1' }), /at least as large/);
  assert.throws(() => run({ min: '1.5' }), /whole number/);
  assert.throws(() => run({ max: 'abc' }), /valid number for To/);
  assert.throws(() => run({ count: '0' }), /at least 1/);
  assert.throws(() => run({ max: '1e13' }), /at most 1000000000000/);
  assert.throws(() => run({ seed: '-1' }), /at least 0/);
});
