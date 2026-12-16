const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { spec, parseItems, groups } = require('./logic.js');
const base = { items: 'Ayesha\nBilal\nFatima\nHamza\nSana\nUsman\nZainab', pick: '', groups: '', seed: '42', dedupe: true };

test('the shuffle keeps every item exactly once and the same seed repeats the draw', () => {
  const a = spec.compute(base), b = spec.compute(base);
  const order = a.table.rows.map(r => r[1]);
  assert.deepEqual(order.slice().sort(), ['Ayesha', 'Bilal', 'Fatima', 'Hamza', 'Sana', 'Usman', 'Zainab']);
  assert.deepEqual(b.table.rows, a.table.rows);
  assert.equal(a.items[1].value, '42');
  const others = [1, 2, 3, 4, 5].map(s => spec.compute({ ...base, seed: String(s) }).table.rows.map(r => r[1]).join());
  assert.ok(others.some(o => o !== order.join()), 'other seeds give other orders');
});

test('Fisher–Yates by hand: a generator that always returns 0 turns A B C D into B C D A', () => {
  // i=3 swaps with 0: D B C A; i=2 swaps with 0: C B D A; i=1 swaps with 0: B C D A.
  assert.deepEqual(L.shuffle(['A', 'B', 'C', 'D'], () => 0), ['B', 'C', 'D', 'A']);
});

test('fair: over 4,000 draws each of 4 names comes first about 1,000 times', () => {
  const firsts = { A: 0, B: 0, C: 0, D: 0 };
  for (let s = 0; s < 4000; s++) firsts[spec.compute({ ...base, items: 'A\nB\nC\nD', seed: String(s) }).items[2].value]++;
  for (const k of Object.keys(firsts)) assert.ok(firsts[k] > 850 && firsts[k] < 1150, `${k} came first ${firsts[k]} times`);
});

test('winners, groups of near-equal size and repeated names', () => {
  const r = spec.compute({ ...base, pick: '2', groups: '3' });
  assert.equal(r.items[0].label, 'Winners (2)');
  assert.equal(r.items[0].value.split(', ').length, 2);
  assert.deepEqual(r.table.rows.map(x => x[1]), [3, 2, 2]); // 7 names in 3 groups
  assert.deepEqual(groups(['a', 'b', 'c', 'd', 'e'], 2), [['a', 'c', 'e'], ['b', 'd']]);
  assert.deepEqual(parseItems('Ali\nali\n\nSara', true), { items: ['Ali', 'Sara'], removed: 1 });
});

test('refuses too few items, bad counts and bad seeds', () => {
  assert.throws(() => spec.compute({ ...base, items: 'Ali' }), /at least two/);
  assert.throws(() => spec.compute({ ...base, items: 'Ali\nali' }), /at least two/);
  assert.throws(() => spec.compute({ ...base, pick: '8' }), /at most 7/);
  assert.throws(() => spec.compute({ ...base, groups: '1' }), /at least 2/);
  assert.throws(() => spec.compute({ ...base, seed: 'abc' }), /valid number for Seed/);
  assert.throws(() => spec.compute({ ...base, seed: '0x10' }), /valid number for Seed/);
  assert.throws(() => spec.compute({ ...base, pick: '1.5' }), /whole number/);
});

test('a blank seed makes a fresh random draw and reports its seed', () => {
  const r = spec.compute({ ...base, seed: '' });
  const seed = Number(r.items[1].value);
  assert.ok(Number.isInteger(seed) && seed >= 0 && seed <= 4294967295);
  assert.deepEqual(spec.compute({ ...base, seed: String(seed) }).table.rows, r.table.rows);
});
