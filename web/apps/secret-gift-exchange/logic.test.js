const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, draw } = require('./logic.js');
const L = require('../../shared/lib.js');
const base = { people: 'Ali\nSara\nBilal\nHina\nUsman\nAyesha', apart: 'Ali - Sara', noSwap: true, budget: '2000', date: '2026-12-25', seed: '4242' };
const run = o => spec.compute(Object.assign({}, base, o));
const pairsOf = r => new Map(r.table.rows);

test('every person gives once and gets once, never themselves, rules and no-swap respected (many draw numbers)', () => {
  for (let seed = 1; seed <= 60; seed++) {
    const p = pairsOf(run({ seed: String(seed) }));
    const people = ['Ali', 'Sara', 'Bilal', 'Hina', 'Usman', 'Ayesha'];
    assert.deepEqual([...p.keys()].sort(), [...people].sort());
    assert.deepEqual([...p.values()].sort(), [...people].sort());
    for (const [g, r] of p) {
      assert.notEqual(g, r);
      assert.notEqual(p.get(r), g, `swap ${g} <-> ${r} with seed ${seed}`);
    }
    assert.ok(p.get('Ali') !== 'Sara' && p.get('Sara') !== 'Ali');
  }
});

test('worked by hand: A, B, C, D with A-B and C-D kept apart and no swaps has exactly two draws', () => {
  // A must give C or D. If A -> C, C (not D, not A: swap) -> B, B -> D, D -> A. If A -> D: D -> B, B -> C, C -> A.
  const allowed = [['A>C', 'B>D', 'C>B', 'D>A'], ['A>D', 'B>C', 'C>A', 'D>B']].map(x => x.join(' '));
  const seen = new Set();
  for (let seed = 1; seed <= 30; seed++) {
    const r = run({ people: 'A\nB\nC\nD', apart: 'A - B\nC, D', seed: String(seed), budget: '' });
    const key = r.table.rows.map(([g, x]) => `${g}>${x}`).sort().join(' ');
    assert.ok(allowed.includes(key), key);
    seen.add(key);
  }
  assert.equal(seen.size, 2); // both draws come up
});

test('same draw number gives the same pairs; slips, budget total and date by hand', () => {
  const a = run({}), b = run({});
  assert.deepEqual(a.table.rows, b.table.rows);
  assert.equal(a.items[1].value, '6 (one each), Rs 2,000 each, Rs 12,000 in all');
  assert.equal(a.items[2].value, '1 line, all respected');
  // 25 Dec 2026 is a Friday
  assert.match(a.text, /Budget: Rs 2,000\. Exchange on Friday, 25 December 2026\./);
  assert.equal(a.text.split('cut here').length, 6);
  // order of names in a keep-apart line and case do not matter
  assert.deepEqual(run({ apart: 'sara & ALI' }).table.rows, a.table.rows);
});

test('impossible rules are explained instead of looping', () => {
  // 3 people, A and B apart: A and B must both give to C, who can receive only once.
  assert.throws(() => run({ people: 'A\nB\nC', apart: 'A - B', noSwap: false }), /No fair draw is possible.*too few people/);
  // A kept from C and D: A can only give to B, and only B may give to A, which is a swap.
  assert.throws(() => run({ people: 'A\nB\nC\nD', apart: 'A, C\nA - D' }), /no swaps\. Remove a rule, untick "No swaps"/);
  // With swaps allowed the only draw is A <-> B and C <-> D.
  assert.deepEqual(run({ people: 'A\nB\nC\nD', apart: 'A, C\nA - D', noSwap: false }).table.rows, [['A', 'B'], ['B', 'A'], ['C', 'D'], ['D', 'C']]);
  assert.throws(() => run({ people: 'A\nB\nC\nD', apart: 'A, B, C, D' }), /kept apart from everyone/);
  // direct check of the search: 3 people, no rules, no swaps -> a 3-cycle
  const r = draw(3, [[false, false, false], [false, false, false], [false, false, false]], true, L.rng(7));
  assert.ok(r.to.every((x, i) => x !== i && r.to[x] !== i));
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ people: 'Ali\nSara' }), /at least 3 people/);
  assert.throws(() => run({ people: 'Ali\nSara\nali' }), /listed twice/);
  assert.throws(() => run({ apart: 'Ali - Zara' }), /"Zara" is not in the list/);
  assert.throws(() => run({ apart: 'Ali' }), /at least two names/);
  assert.throws(() => run({ budget: 'two thousand' }), /valid number/);
  assert.throws(() => run({ budget: '-5' }), /at least 0/);
  assert.throws(() => run({ date: '2026-02-30' }), /not a real calendar date/);
  assert.throws(() => run({ seed: '' }), /Enter a draw number/);
  assert.throws(() => run({ seed: '1.5' }), /whole number/);
  assert.throws(() => run({ people: Array.from({ length: 101 }, (_, i) => 'P' + i).join('\n') }), /At most 100/);
});
