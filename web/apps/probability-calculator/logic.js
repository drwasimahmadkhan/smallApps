(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'probability-calculator', name: 'Probability Calculator', tagline: 'Combinations, permutations and basic probability',
    features: ['Combinations (nCr) and permutations (nPr), exact for n up to 1,000', 'With and without repetition', 'Probability of an event as a fraction, decimal, percent and odds', 'Chance of it happening at least once, every time or never in repeated trials'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  function whole(value, label, min, max) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s === '') L.fail(`Enter ${label}.`);
    if (!/^\d+$/.test(s)) L.fail(`${label} must be a whole number (like 6).`);
    return L.num(s, label, { min, max, integer: true });
  }

  /** Exact nCr and nPr with BigInt. */
  function nCr(n, r) {
    if (r < 0 || r > n) return 0n;
    const k = Math.min(r, n - r);
    let c = 1n;
    for (let i = 1; i <= k; i++) c = c * BigInt(n - k + i) / BigInt(i); // stays whole at every step
    return c;
  }
  function nPr(n, r) {
    if (r < 0 || r > n) return 0n;
    let p = 1n;
    for (let i = 0; i < r; i++) p *= BigInt(n - i);
    return p;
  }
  /** Commas for up to 21 digits, otherwise scientific with the digit count. */
  function showBig(b) {
    const s = b.toString();
    if (s.length <= 21) return BigInt(s).toLocaleString('en-US');
    let e = s.length - 1, m = (Number(s.slice(0, 8)) / 1e7).toFixed(4); // rounded, not cut off
    if (m === '10.0000') { m = '1.0000'; e++; }
    return `≈ ${m} × 10^${e} (${s.length} digits)`;
  }
  function gcd(a, b) { while (b) [a, b] = [b, a % b]; return a; }
  function pct(p) {
    if (p === 0) return '0%';
    const x = p * 100;
    if (x < 0.0001) return x.toExponential(3) + '%';
    return L.fmtSmart(L.round(x, 4), 4) + '%';
  }

  function chances(fav, total, trials) {
    const p = fav / total;
    return { p, atLeastOnce: 1 - Math.pow(1 - p, trials), every: Math.pow(p, trials), never: Math.pow(1 - p, trials) };
  }

  const spec = {
    inputs: [
      { id: 'n', label: 'Total items to choose from (n)', type: 'number', value: '49' },
      { id: 'r', label: 'Items chosen (r)', type: 'number', value: '6' },
      { id: 'fav', label: 'Favourable outcomes (optional)', type: 'number', value: '1', help: 'For one event: for example 1 way to roll a six...' },
      { id: 'total', label: 'Total equally likely outcomes', type: 'number', value: '6', help: '...out of 6 sides.' },
      { id: 'trials', label: 'Number of tries', type: 'number', value: '4' }
    ],
    compute(v) {
      const n = whole(v.n, 'Total items (n)', 0, 1000);
      const r = whole(v.r, 'Items chosen (r)', 0, 1000);
      const C = nCr(n, r), P = nPr(n, r), Rep = BigInt(n) ** BigInt(r), CR = n === 0 ? (r === 0 ? 1n : 0n) : nCr(n + r - 1, r);
      const items = [];
      if (r > n) items.push({ label: 'Combinations nCr', value: `0: you cannot choose ${r} different items from ${n}` });
      else {
        items.push({ label: `Combinations ${n}C${r} (order does not matter)`, value: showBig(C) });
        items.push({ label: `Permutations ${n}P${r} (order matters)`, value: showBig(P) });
        items.push({ label: 'Chance of one particular combination', value: `1 in ${showBig(C)}` + (C <= 10n ** 15n ? ` (${pct(1 / Number(C))})` : '') });
      }
      const rows = [
        ['Combinations, no repetition: n! / (r!(n-r)!)', showBig(C)],
        ['Permutations, no repetition: n! / (n-r)!', showBig(P)],
        ['Permutations with repetition: n^r', showBig(Rep)],
        ['Combinations with repetition: (n+r-1)! / (r!(n-1)!)', showBig(CR)]];
      if (!blank(v.fav) || !blank(v.total)) {
        const total = whole(v.total, 'Total outcomes', 1, 1e12);
        const fav = whole(v.fav, 'Favourable outcomes', 0, 1e12);
        if (fav > total) L.fail('Favourable outcomes cannot be more than the total outcomes.');
        const k = blank(v.trials) ? 1 : whole(v.trials, 'Number of tries', 1, 100000);
        const c = chances(fav, total, k);
        const g = gcd(fav, total) || 1;
        items.push({ label: 'Probability of the event', value: `${fav / g}/${total / g} = ${pct(c.p)}`, highlight: r > n });
        items.push({ label: 'Odds for : against', value: `${fav / g} : ${(total - fav) / g}` });
        if (k > 1) {
          items.push({ label: `At least once in ${k} tries`, value: pct(c.atLeastOnce) });
          items.push({ label: `Every one of ${k} tries`, value: pct(c.every) });
          items.push({ label: `Never in ${k} tries`, value: pct(c.never) });
        }
      }
      return {
        items,
        table: { caption: `Counting for n = ${n}, r = ${r}`, columns: ['Count', 'Value'], rows },
        note: 'Repeated tries assume each try is independent and equally likely, like rolling a fair die. "At least once" is 1 minus the chance of never.'
      };
    }
  };
  return { meta, spec, nCr, nPr, chances, showBig };
});
