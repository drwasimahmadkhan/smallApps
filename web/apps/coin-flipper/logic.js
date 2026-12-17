(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'coin-flipper', name: 'Coin Flipper', tagline: 'Fair coin toss with history',
    features: ['A fair 50/50 toss from the browser\'s secure random numbers', 'Flip once or up to 1,000 times at a press',
      'Name the sides for a cricket toss or a decision ("Ali bats, Bilal bats")', 'History of every flip since the page was opened, with counts and the longest streak',
      'A fairness check: how often a fair coin lands this far from half'] };

  const MAX_FLIPS = 1000, MAX_HISTORY = 10000, TWO32 = 4294967296;
  let history = []; // flips since the page was opened (0 = first side, 1 = second side)

  function clearHistory() { history = []; }
  function flip(count, rand) { return Array.from({ length: count }, () => (rand() < 0.5 ? 0 : 1)); }

  function longestStreak(list) {
    let best = { len: 0, side: 0 }, cur = 0;
    for (let i = 0; i < list.length; i++) {
      cur = i > 0 && list[i] === list[i - 1] ? cur + 1 : 1;
      if (cur > best.len) best = { len: cur, side: list[i] };
    }
    return best;
  }

  /** Chance that a fair coin lands at least as far from half as k of n (two-sided, exact binomial). */
  function fairChance(k, n) {
    if (n === 0) return 1;
    const dev = Math.abs(k - n / 2);
    // pmf by recurrence in log space: log C(n, i) - n log 2
    let logC = 0, total = 0;
    const l2 = n * Math.LN2;
    for (let i = 0; i <= n; i++) {
      if (i > 0) logC += Math.log((n - i + 1) / i);
      if (Math.abs(i - n / 2) >= dev - 1e-9) total += Math.exp(logC - l2);
    }
    return Math.min(1, total);
  }

  function sides(text) {
    const parts = String(text === undefined || text === null ? '' : text).split(',').map(s => s.trim()).filter(Boolean);
    if (parts.length !== 2) L.fail('Give the two sides separated by a comma, like "Heads, Tails".');
    if (parts[0].toLowerCase() === parts[1].toLowerCase()) L.fail('The two sides need different names.');
    if (parts.some(p => p.length > 40)) L.fail('Keep each side\'s name to 40 characters.');
    return parts;
  }

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const share = (k, n) => `${L.fmt(k, 0)} (${L.fmt(n ? k / n * 100 : 0, 1)}%)`;

  const spec = {
    button: 'Flip',
    inputs: [
      { id: 'count', label: 'Flips per press', type: 'number', value: '1' },
      { id: 'names', label: 'Side names', type: 'text', value: 'Heads, Tails', help: 'Two names with a comma, e.g. "Ali bats first, Bilal bats first".' },
      { id: 'keep', label: 'Keep a history of my flips (cleared when the page is closed)', type: 'checkbox', value: true },
      { id: 'seed', label: 'Seed (blank for a fresh fair toss)', type: 'number', value: '', help: 'Only to repeat a toss for checking: the same seed always gives the same flips.' }
    ],
    compute(v) {
      const names = sides(v.names);
      const count = L.num(v.count, 'Flips per press', { integer: true, min: 1, max: MAX_FLIPS });
      const seed = blank(v.seed) ? null : L.num(v.seed, 'Seed', { integer: true, min: 0, max: TWO32 - 1 });
      const keep = v.keep === undefined ? true : !!v.keep;
      const now = flip(count, L.rng(seed === null ? undefined : seed));
      if (keep) history = history.concat(now).slice(-MAX_HISTORY); else history = [];
      const all = keep ? history : now;
      const n = all.length, first = all.filter(x => x === 0).length;
      const st = longestStreak(all);
      const p = fairChance(first, n);
      const nowFirst = now.filter(x => x === 0).length;
      const items = [
        { label: count === 1 ? 'Result' : `This press (${count} flips)`, value: count === 1 ? names[now[0]] : `${names[0]} ${nowFirst}, ${names[1]} ${count - nowFirst}` },
        { label: keep ? `Flips so far` : 'Flips', value: L.fmt(n, 0) + (keep && n === MAX_HISTORY ? ' (the latest 10,000 kept)' : '') },
        { label: names[0], value: share(first, n) },
        { label: names[1], value: share(n - first, n) },
        { label: 'Longest streak', value: `${st.len} × ${names[st.side]}` },
        { label: 'Fairness check', value: n < 10 ? 'flip at least 10 times to judge' :
          `a fair coin lands this far from half ${L.fmt(p * 100, 1)}% of the time` + (p < 0.01 ? ' (very unusual)' : p < 0.05 ? ' (unusual)' : ' (normal)') }
      ];
      const start = Math.max(0, n - 100);
      return {
        items,
        bars: [{ label: names[0], value: first, max: n || 1, display: share(first, n) }, { label: names[1], value: n - first, max: n || 1, display: share(n - first, n) }],
        table: { caption: n > 100 ? 'Latest 100 flips, newest first' : 'Flips, newest first', columns: ['Flip #', 'Result'],
          rows: all.slice(start).map((x, i) => [String(start + i + 1), names[x]]).reverse() },
        note: 'Each flip is a 50/50 draw from the browser\'s secure random generator, done on your device.' + (seed !== null ? ` Seed ${seed} gives the same flips every time.` : '')
      };
    }
  };
  return { meta, spec, flip, longestStreak, fairChance, clearHistory };
});
