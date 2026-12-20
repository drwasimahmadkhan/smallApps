(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'random-number-generator', name: 'Random Number Generator', tagline: 'Random numbers in a range without repeats',
    features: ['Whole numbers between any two limits, both included', 'No repeats unless you allow them', 'Unbiased: every number is equally likely, even in huge ranges',
      'Uses the browser\'s secure random numbers; a seed repeats a draw so others can check it', 'Sorted or in drawn order, with sum and average'] };

  const LIMIT = 1e12;         // largest allowed size of the range |min|, |max|
  const MAX_COUNT = 10000;
  const TWO32 = 4294967296;
  const TWO53 = 9007199254740992;

  /** Unbiased whole number 0 .. n-1 from a rand() giving multiples of 2^-32 (rejection sampling, no modulo bias). */
  function below(rand, n) {
    if (n <= TWO32) {
      const limit = Math.floor(TWO32 / n) * n;
      for (;;) { const x = Math.floor(rand() * TWO32); if (x < limit) return x % n; }
    }
    const limit = Math.floor(TWO53 / n) * n;
    for (;;) {
      const x = Math.floor(rand() * TWO32) * 2097152 + Math.floor(rand() * 2097152); // 32 + 21 = 53 random bits
      if (x < limit) return x % n;
    }
  }

  /** count numbers from min..max (both included); unique = no number twice. */
  function draw(min, max, count, unique, rand) {
    const n = max - min + 1;
    if (unique && count > n) L.fail(`There are only ${L.fmt(n, 0)} whole numbers from ${min} to ${max}, so you cannot draw ${L.fmt(count, 0)} without repeats.`);
    const out = [];
    if (!unique) { for (let i = 0; i < count; i++) out.push(min + below(rand, n)); return out; }
    if (n <= 100000 && count * 4 > n) {
      // Dense draw: partial Fisher-Yates shuffle of the whole range.
      const a = Array.from({ length: n }, (_, i) => min + i);
      for (let i = 0; i < count; i++) { const j = i + below(rand, n - i); const t = a[i]; a[i] = a[j]; a[j] = t; out.push(a[i]); }
      return out;
    }
    const seen = new Set();
    while (out.length < count) { const x = min + below(rand, n); if (!seen.has(x)) { seen.add(x); out.push(x); } }
    return out;
  }

  const blank = x => x === undefined || x === null || String(x).trim() === '';

  const spec = {
    button: 'Generate',
    inputs: [
      { id: 'min', label: 'From (smallest)', type: 'number', value: '1' },
      { id: 'max', label: 'To (largest)', type: 'number', value: '100' },
      { id: 'count', label: 'How many numbers', type: 'number', value: '6' },
      { id: 'unique', label: 'No repeats (each number at most once)', type: 'checkbox', value: true },
      { id: 'sorted', label: 'Sort from smallest to largest', type: 'checkbox', value: false },
      { id: 'seed', label: 'Seed (blank for a fresh random draw)', type: 'number', value: '', help: 'Type the seed shown after a draw to get exactly the same numbers again.' }
    ],
    compute(v) {
      const opt = { integer: true, min: -LIMIT, max: LIMIT };
      const min = L.num(v.min, 'From', opt);
      const max = L.num(v.max, 'To', opt);
      if (max < min) L.fail('"To" must be at least as large as "From".');
      const count = L.num(v.count, 'How many numbers', { integer: true, min: 1, max: MAX_COUNT });
      const unique = v.unique === undefined ? true : !!v.unique;
      const seed = blank(v.seed) ? Math.floor(L.rng()() * TWO32) : L.num(v.seed, 'Seed', { integer: true, min: 0, max: TWO32 - 1 });
      const drawn = draw(min, max, count, unique, L.rng(seed));
      const list = v.sorted ? drawn.slice().sort((a, b) => a - b) : drawn;
      const total = list.reduce((a, b) => a + b, 0);
      const repeats = list.length - new Set(list).size;
      return {
        items: [
          { label: count === 1 ? 'Your number' : 'Your numbers', value: list.length <= 20 ? list.join(', ') : list.slice(0, 20).join(', ') + ', …' },
          { label: 'Range', value: `${L.fmt(min, 0)} to ${L.fmt(max, 0)} (${L.fmt(max - min + 1, 0)} possible numbers, both ends included)` },
          { label: 'Sum / average', value: `${L.fmt(total, 0)} / ${L.fmtSmart(total / list.length, 2)}` },
          { label: 'Repeats', value: unique ? 'none (no-repeat draw)' : repeats ? `${repeats} repeated number${repeats > 1 ? 's' : ''}` : 'none this time' },
          { label: 'Seed', value: String(seed) }
        ],
        text: list.join('\n'),
        filename: 'random-numbers.txt',
        table: { caption: v.sorted ? 'Sorted' : 'In the order drawn', columns: ['#', 'Number'], rows: list.map((x, i) => [String(i + 1), String(x)]), limit: 500 },
        note: 'Drawn on your device with the browser\'s secure random generator (or from the seed you typed). Nothing is sent anywhere.'
      };
    }
  };
  return { meta, spec, draw, below };
});
