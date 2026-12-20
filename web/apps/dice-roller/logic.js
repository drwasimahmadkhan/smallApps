(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'dice-roller', name: 'Dice Roller', tagline: 'Roll any dice for games',
    features: ['Dice notation: 2d6 for Ludo or Monopoly, d20+5, 3d8-1, d% for 1 to 100', 'Keep the highest or lowest dice: 4d6kh3 for role-playing stats',
      'Roll many times at once with every die shown', 'Exact odds: lowest, highest, average and the chance of reaching a target', 'Fair secure random rolls; a seed repeats a roll'] };

  const MAX_DICE = 100, MAX_SIDES = 1000, MAX_TERMS = 10, MAX_ROLLS = 100, ENUM_LIMIT = 300000;
  const TWO32 = 4294967296;

  /** Parse "2d6 + d20 - 1" or "4d6kh3" into terms. */
  function parse(text) {
    const s = String(text === undefined || text === null ? '' : text).toLowerCase().replace(/\s+/g, '');
    if (!s) L.fail('Enter the dice to roll, like 2d6 or d20+5.');
    if (s.length > 200) L.fail('The dice text is too long.');
    const terms = [];
    const re = /([+-]?)([^+-]+)/g;
    let m, consumed = 0;
    while ((m = re.exec(s))) {
      if (m.index !== consumed) break;
      consumed = re.lastIndex;
      const sign = m[1] === '-' ? -1 : 1;
      if (!m[1] && terms.length) L.fail(`Could not read "${text}".`);
      const t = m[2];
      let d;
      if (/^\d+$/.test(t)) {
        const c = Number(t);
        if (c > 1000000) L.fail('A number added to the roll must be at most 1,000,000.');
        terms.push({ sign, constant: c });
      } else if ((d = /^(\d*)d(\d+|%)(?:(kh|kl|k)(\d+))?$/.exec(t))) {
        const n = d[1] === '' ? 1 : Number(d[1]);
        const sides = d[2] === '%' ? 100 : Number(d[2]);
        if (n < 1 || n > MAX_DICE) L.fail(`Roll between 1 and ${MAX_DICE} dice at a time (in "${t}").`);
        if (sides < 2 || sides > MAX_SIDES) L.fail(`A die needs 2 to ${MAX_SIDES} sides (in "${t}").`);
        let keep = n, high = true;
        if (d[3]) {
          keep = Number(d[4]); high = d[3] !== 'kl';
          if (keep < 1 || keep > n) L.fail(`In "${t}", keep between 1 and ${n} dice.`);
        }
        terms.push({ sign, n, sides, keep, high, text: t });
      } else {
        L.fail(`Could not read "${t}". Write dice like 2d6, d20, 4d6kh3 (keep highest 3) or 2d20kl1 (keep lowest 1), joined with + or -.`);
      }
    }
    if (consumed !== s.length || !terms.length) L.fail(`Could not read "${text}". Write dice like 2d6 or d20+5.`);
    if (terms.length > MAX_TERMS) L.fail(`Use at most ${MAX_TERMS} parts.`);
    if (terms.reduce((a, t) => a + (t.n || 0), 0) > MAX_DICE) L.fail(`Roll at most ${MAX_DICE} dice in total.`);
    return terms;
  }

  function die(rand, sides) {
    const limit = Math.floor(TWO32 / sides) * sides;
    for (;;) { const x = Math.floor(rand() * TWO32); if (x < limit) return 1 + (x % sides); }
  }

  function kept(rolls, t) {
    if (t.keep === t.n) return rolls.map(() => true);
    const order = rolls.map((r, i) => i).sort((a, b) => (t.high ? rolls[b] - rolls[a] : rolls[a] - rolls[b]) || a - b);
    const keepSet = new Set(order.slice(0, t.keep));
    return rolls.map((r, i) => keepSet.has(i));
  }

  function rollOnce(terms, rand) {
    let total = 0;
    const parts = [];
    for (const t of terms) {
      if (t.constant !== undefined) { total += t.sign * t.constant; parts.push((t.sign < 0 ? '- ' : '+ ') + t.constant); continue; }
      const rolls = Array.from({ length: t.n }, () => die(rand, t.sides));
      const k = kept(rolls, t);
      const sub = rolls.reduce((a, r, i) => a + (k[i] ? r : 0), 0);
      total += t.sign * sub;
      parts.push(`${t.sign < 0 ? '- ' : parts.length ? '+ ' : ''}${t.text} [${rolls.map((r, i) => (k[i] ? r : `(${r})`)).join(', ')}]`);
    }
    return { total, detail: parts.join(' ') };
  }

  // ---- exact distribution of the total: { min, p } with p[i] = chance of total min + i ----
  function addDie(dist, sides) {
    const p = dist.p, out = new Float64Array(p.length + sides - 1);
    let win = 0;
    for (let k = 0; k < out.length; k++) {
      if (k < p.length) win += p[k];
      if (k - sides >= 0) win -= p[k - sides];
      out[k] = win / sides;
    }
    return { min: dist.min + 1, p: out };
  }
  function convolve(a, b) {
    const out = new Float64Array(a.p.length + b.p.length - 1);
    for (let i = 0; i < a.p.length; i++) if (a.p[i]) for (let j = 0; j < b.p.length; j++) out[i + j] += a.p[i] * b.p[j];
    return { min: a.min + b.min, p: out };
  }
  function negate(d) { return { min: -(d.min + d.p.length - 1), p: Float64Array.from(d.p).reverse() }; }
  /** Keep-highest/lowest by trying every outcome (only when there are few enough). */
  function keepDist(t) {
    const total = Math.pow(t.sides, t.n);
    if (total > ENUM_LIMIT) return null;
    const p = new Float64Array(t.keep * t.sides + 1);
    const rolls = new Array(t.n).fill(1);
    for (let c = 0; c < total; c++) {
      const sorted = rolls.slice().sort((a, b) => (t.high ? b - a : a - b));
      let s = 0; for (let i = 0; i < t.keep; i++) s += sorted[i];
      p[s] += 1 / total;
      for (let i = 0; i < t.n; i++) { if (rolls[i] < t.sides) { rolls[i]++; break; } rolls[i] = 1; }
    }
    return { min: 0, p };
  }
  function distribution(terms) {
    let d = { min: 0, p: new Float64Array([1]) };
    for (const t of terms) {
      if (t.constant !== undefined) { d = { min: d.min + t.sign * t.constant, p: d.p }; continue; }
      if (t.keep === t.n) {
        // Plain dice go straight onto the running total; a subtracted die is 1..s shifted down by s + 1.
        for (let i = 0; i < t.n; i++) { d = addDie(d, t.sides); if (t.sign < 0) d = { min: d.min - (t.sides + 1), p: d.p }; }
        continue;
      }
      let td = keepDist(t);
      if (!td) return null;
      if (t.sign < 0) td = negate(td);
      if (d.p.length * td.p.length > 5e7) return null;
      d = convolve(d, td);
    }
    return d;
  }

  const pctText = x => (x > 0 && x < 0.0001 ? '< 0.01%' : L.fmt(x * 100, 2) + '%');
  const blank = x => x === undefined || x === null || String(x).trim() === '';

  const spec = {
    button: 'Roll',
    inputs: [
      { id: 'dice', label: 'Dice to roll', type: 'text', value: '2d6', placeholder: '2d6, d20+5, 4d6kh3, d%',
        help: '2d6 = two six-sided dice. d20+5 adds 5. 4d6kh3 keeps the highest 3, 2d20kl1 the lowest 1. d% is 1 to 100.' },
      { id: 'times', label: 'How many rolls', type: 'number', value: '1' },
      { id: 'target', label: 'Chance of a total of at least (optional)', type: 'number', value: '' },
      { id: 'seed', label: 'Seed (blank for fresh random rolls)', type: 'number', value: '' }
    ],
    compute(v) {
      const terms = parse(v.dice);
      const times = L.num(v.times, 'How many rolls', { integer: true, min: 1, max: MAX_ROLLS });
      const seed = blank(v.seed) ? Math.floor(L.rng()() * TWO32) : L.num(v.seed, 'Seed', { integer: true, min: 0, max: TWO32 - 1 });
      const rand = L.rng(seed);
      const rolls = Array.from({ length: times }, () => rollOnce(terms, rand));
      const lo = terms.reduce((a, t) => a + (t.constant !== undefined ? t.sign * t.constant : t.sign > 0 ? t.keep : -t.keep * t.sides), 0);
      const hi = terms.reduce((a, t) => a + (t.constant !== undefined ? t.sign * t.constant : t.sign > 0 ? t.keep * t.sides : -t.keep), 0);
      const dist = distribution(terms);
      const mean = dist ? L.round(dist.p.reduce((a, p, i) => a + p * (dist.min + i), 0), 6) : null;
      const items = [
        { label: times === 1 ? 'Total' : 'Totals', value: rolls.map(r => r.total).join(', ') },
        { label: 'Dice', value: times === 1 ? rolls[0].detail : `${times} rolls, see the table` },
        { label: 'Lowest / highest possible', value: `${lo} / ${hi}` },
        { label: 'Average total', value: mean === null ? 'too many combinations to work out' : L.fmtSmart(mean, 2) }
      ];
      if (times > 1) items.push({ label: 'Average of these rolls', value: L.fmtSmart(rolls.reduce((a, r) => a + r.total, 0) / times, 2) });
      if (!blank(v.target)) {
        const target = L.num(v.target, 'the target total', { integer: true, min: -1e9, max: 1e9 });
        let pr = null;
        if (dist) { pr = 0; for (let i = 0; i < dist.p.length; i++) if (dist.min + i >= target) pr += dist.p[i]; pr = Math.min(1, pr); }
        items.push({ label: `Chance of ${target} or more`, value: pr === null ? 'too many combinations to work out' : pctText(pr), highlight: true });
      }
      const out = {
        items,
        table: { caption: 'Rolls (dice in brackets were dropped)', columns: ['#', 'Dice', 'Total'], rows: rolls.map((r, i) => [String(i + 1), r.detail, String(r.total)]) },
        note: `Seed ${seed}. Each die is drawn with no bias from the browser's secure random generator.`
      };
      if (dist && dist.p.length <= 40) {
        out.bars = Array.from(dist.p, (p, i) => ({ label: String(dist.min + i), value: p, display: pctText(p) }));
      }
      return out;
    }
  };
  return { meta, spec, parse, distribution, rollOnce };
});
