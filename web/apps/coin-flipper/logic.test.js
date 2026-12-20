const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { spec, flip, longestStreak, fairChance, clearHistory } = require('./logic.js');
const run = v => spec.compute(Object.assign({ count: '1', names: 'Heads, Tails', keep: true, seed: '' }, v));

test('history adds up across presses and counts each side', () => {
  clearHistory();
  run({ count: '5', seed: '1' });
  const r = run({ count: '5', seed: '2' });
  assert.equal(r.items[1].value, '10');
  const h = Number(r.items[2].value.split(' ')[0]), t = Number(r.items[3].value.split(' ')[0]);
  assert.equal(h + t, 10);
  assert.equal(r.table.rows.length, 10);
  assert.equal(r.table.rows[0][0], '10'); // newest first
  const off = run({ count: '3', keep: false, seed: '3' });
  assert.equal(off.items[1].value, '3'); // history cleared when unticked
});

test('the coin is fair: 100,000 flips land within 1% of half', () => {
  const f = flip(100000, L.rng(11));
  const heads = f.filter(x => x === 0).length;
  assert.ok(Math.abs(heads - 50000) < 1000, String(heads));
});

test('longest streak and the fairness check by hand', () => {
  assert.deepEqual(longestStreak([0, 1, 1, 1, 0, 0]), { len: 3, side: 1 });
  assert.deepEqual(longestStreak([0]), { len: 1, side: 0 });
  // 8 heads of 10: P(X <= 2) + P(X >= 8) = 2 x (1 + 10 + 45) / 1024 = 112/1024 = 10.94%
  assert.ok(Math.abs(fairChance(8, 10) - 112 / 1024) < 1e-12);
  assert.equal(fairChance(5, 10), 1); // exactly half is always "this far"
  assert.ok(Math.abs(fairChance(0, 3) - 2 / 8) < 1e-12);
});

test('named sides: a single toss shows the winning name', () => {
  clearHistory();
  const r = run({ names: 'Ali bats first, Bilal bats first', seed: '7' });
  assert.ok(['Ali bats first', 'Bilal bats first'].includes(r.items[0].value));
  assert.equal(r.items[5].value, 'flip at least 10 times to judge');
});

test('refuses bad side names and counts with a friendly message', () => {
  assert.throws(() => run({ names: 'Heads' }), /two sides/);
  assert.throws(() => run({ names: 'Heads, heads' }), /different names/);
  assert.throws(() => run({ count: '1001' }), /at most 1000/);
  assert.throws(() => run({ count: 'two' }), /valid number/);
  assert.throws(() => run({ seed: '1.5' }), /whole number/);
});
