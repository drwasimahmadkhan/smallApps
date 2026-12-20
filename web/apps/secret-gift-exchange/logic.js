(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'secret-gift-exchange', name: 'Secret Gift Exchange', tagline: 'Random gift exchange pairs',
    features: ['Everyone gives one gift and gets one gift; nobody draws themselves',
      'Keep couples or families apart: list people who must not draw each other',
      'Optionally no swaps, so A and B never simply buy for each other',
      'A draw number makes the draw repeatable: same names and number, same pairs',
      'One printable slip per person with the budget and exchange date, and a CSV of all pairs']
  };

  const MAX_PEOPLE = 100;

  function names(text) {
    const list = L.lines(text).map(s => s.trim()).filter(Boolean);
    for (const n of list) if (n.length > 40) L.fail(`The name "${n.slice(0, 20)}..." is too long (40 characters at most).`);
    if (list.length < 3) L.fail('Add at least 3 people, one name per line.');
    if (list.length > MAX_PEOPLE) L.fail(`At most ${MAX_PEOPLE} people in one draw.`);
    const seen = new Map();
    for (const n of list) {
      const k = n.toLowerCase();
      if (seen.has(k)) L.fail(`"${n}" is listed twice. Give each person a different name (add an initial, like "Ali K").`);
      seen.set(k, n);
    }
    return list;
  }

  /** Each line is a group of people (2 or more) who must not draw each other. */
  function groups(text, people) {
    const index = new Map(people.map((p, i) => [p.toLowerCase(), i]));
    const out = [];
    L.lines(text).forEach((line, li) => {
      if (!line.trim()) return;
      const parts = line.split(/\s*(?:,|&|\+|\/|\s-\s)\s*/).map(s => s.trim()).filter(Boolean);
      if (parts.length < 2) L.fail(`Line ${li + 1} of "keep apart": list at least two names, like "Ali - Sara" or "Ali, Sara, Zara".`);
      const ids = parts.map(p => {
        if (!index.has(p.toLowerCase())) L.fail(`Line ${li + 1} of "keep apart": "${p}" is not in the list of people.`);
        return index.get(p.toLowerCase());
      });
      out.push([...new Set(ids)]);
    });
    return out;
  }

  /**
   * A random assignment giver -> receiver (an array: to[i] = receiver of i).
   * Tries plain random shuffles first (every valid draw equally likely), then a
   * randomised search, which also proves when no valid draw exists.
   */
  function draw(n, banned, noSwap, rand) {
    const ok = (g, r, to) => g !== r && !banned[g][r] && !(noSwap && to[r] === g);
    const valid = to => to.every((r, g) => g !== r && !banned[g][r] && !(noSwap && to[r] === g));
    const ids = [...Array(n).keys()];
    for (let t = 0; t < 4000; t++) {
      const to = L.shuffle(ids, rand);
      if (valid(to)) return { to };
    }
    // A perfect matching must exist at all (ignoring swaps); if not, say so at once.
    const match = new Array(n).fill(-1);
    const augment = (g, seen) => {
      for (let r = 0; r < n; r++) {
        if (r === g || banned[g][r] || seen[r]) continue;
        seen[r] = true;
        if (match[r] === -1 || augment(match[r], seen)) { match[r] = g; return true; }
      }
      return false;
    };
    for (let g = 0; g < n; g++) if (!augment(g, new Array(n).fill(false))) return { impossible: true, evenWithSwaps: true };
    // Search: givers with the fewest choices first, receivers in random order.
    const bans = banned.map(row => row.filter(Boolean).length);
    const order = L.shuffle(ids, rand).sort((a, b) => bans[b] - bans[a]);
    const to = new Array(n).fill(-1), taken = new Array(n).fill(false);
    let steps = 0;
    function go(k) {
      if (k === n) return true;
      if (++steps > 2000000) return null;
      const g = order[k];
      for (const r of L.shuffle(ids, rand)) {
        if (taken[r] || !ok(g, r, to)) continue;
        to[g] = r; taken[r] = true;
        const res = go(k + 1);
        if (res) return true;
        if (res === null) return null;
        to[g] = -1; taken[r] = false;
      }
      return false;
    }
    const res = go(0);
    if (res === null) return { tooHard: true };
    return res ? { to } : { impossible: true };
  }

  const spec = {
    inputs: [
      { id: 'people', label: 'People (one name per line)', type: 'textarea', rows: 7, value: 'Ali\nSara\nBilal\nHina\nUsman\nAyesha', wide: true },
      { id: 'apart', label: 'Keep apart: people who must not draw each other (one group per line, like "Ali - Sara")', type: 'textarea', rows: 3, value: 'Ali - Sara', wide: true },
      { id: 'noSwap', label: 'No swaps (A and B never just buy for each other)', type: 'checkbox', value: true },
      { id: 'budget', label: 'Gift budget in Rs (optional)', type: 'number', value: '2000' },
      { id: 'date', label: 'Exchange date (optional)', type: 'date', value: '' },
      { id: 'seed', label: 'Draw number (change it to draw again; keep it to get the same pairs back)', type: 'number', value: () => String(L.randInt(L.rng(), 100000, 999999)), help: 'Keep it secret too: anyone with the same names and number can redo the draw.' }
    ],
    compute(v) {
      const people = names(v.people);
      const n = people.length;
      const banned = people.map(() => new Array(n).fill(false));
      for (const g of groups(v.apart, people)) for (const a of g) for (const b of g) if (a !== b) banned[a][b] = true;
      const budgetText = String(v.budget === undefined || v.budget === null ? '' : v.budget).trim();
      const budget = budgetText === '' ? null : L.num(budgetText, 'the gift budget', { min: 0, max: 10000000 });
      const dateText = String(v.date || '').trim();
      const date = dateText ? L.parseDate(dateText, 'the exchange date', { minYear: 1900, maxYear: 2200 }) : null;
      const seedText = String(v.seed === undefined || v.seed === null ? '' : v.seed).trim();
      if (!seedText) L.fail('Enter a draw number (any whole number from 1 to 999,999,999).');
      const seed = L.num(seedText, 'the draw number', { min: 1, max: 999999999, integer: true });

      for (let i = 0; i < n; i++) {
        const choices = banned[i].filter((b, j) => !b && j !== i).length;
        if (choices === 0) L.fail(`${people[i]} is kept apart from everyone else, so has nobody to buy for. Remove a "keep apart" line.`);
      }
      const res = draw(n, banned, !!v.noSwap, L.rng(seed));
      if (res.impossible && res.evenWithSwaps) L.fail('No fair draw is possible with these "keep apart" rules: too few people are left for some to buy for. Remove a rule or add more people.');
      if (res.impossible) L.fail('No fair draw is possible with these "keep apart" rules and no swaps. Remove a rule, untick "No swaps" or add more people.');
      if (res.tooHard) L.fail('Too many "keep apart" rules to find a draw quickly. Remove some rules or add more people.');

      const budgetLine = budget === null ? '' : `Budget: Rs ${L.fmtLakh(budget, 0)}`;
      const dateLine = date ? `Exchange on ${L.longDate(date)}` : '';
      const extra = [budgetLine, dateLine].filter(Boolean).join('. ');
      const pairs = people.map((p, i) => [p, people[res.to[i]]]);
      const slips = pairs.map(([g, r]) => `${g}, you are buying a gift for: ${r}${extra ? '\n' + extra + '.' : ''}`).join('\n\n- - - - - - - - - - cut here - - - - - - - - - -\n\n');
      const rules = groups(v.apart, people).length;
      return {
        items: [
          { label: 'People in the draw', value: String(n) },
          { label: 'Gifts to buy', value: `${n} (one each)${budget === null ? '' : `, Rs ${L.fmtLakh(budget, 0)} each, Rs ${L.fmtLakh(budget * n, 0)} in all`}` },
          { label: 'Keep-apart rules', value: rules ? `${rules} line${rules === 1 ? '' : 's'}, all respected` : 'none' },
          { label: 'Draw number', value: `${seed} (same names, rules and number give the same pairs)` }
        ],
        text: slips,
        filename: `gift-exchange-slips-${seed}.txt`,
        table: { caption: 'All pairs (for the organiser only)', columns: ['Giver', 'Buys a gift for'], rows: pairs },
        note: 'The organiser can see every pair here. To keep it a surprise, print the slips and cut them apart without reading them, or let each person look up only their own line.'
      };
    }
  };
  return { meta, spec, draw, names, groups };
});
