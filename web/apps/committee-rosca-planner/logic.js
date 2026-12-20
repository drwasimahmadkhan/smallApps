(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'committee-rosca-planner',
    name: 'Committee (ROSCA) Planner',
    tagline: 'Payout schedule and fairness check for a rotating savings committee',
    features: ['Payout date and pot for every turn (monthly, fortnightly or weekly)', 'Members can hold more than one share (list a name twice)',
      'Fairness check: what each turn gains or loses in today\'s money', 'Checks that the money paid in equals the money paid out']
  };

  const PER_YEAR = { month: 12, fortnight: 26, week: 52 };

  function roundDate(start, k, every) {
    return every === 'month' ? L.addMonths(start, k) : L.addDays(start, k * (every === 'week' ? 7 : 14));
  }

  /**
   * Each round every share pays `amount` and one share (in list order) takes
   * the whole pot, all on the round date. Gain of a turn = present value (at
   * the given yearly rate) of the pot received minus that of all payments.
   * Gains always add up to zero: the early turns borrow from the late ones.
   */
  function plan(slots, amount, ratePct, every) {
    const N = slots.length;
    const j = Math.pow(1 + ratePct / 100, 1 / PER_YEAR[every]) - 1;
    const disc = k => Math.pow(1 + j, -k);
    let pvPaid = 0;
    for (let t = 0; t < N; t++) pvPaid += amount * disc(t);
    const pot = amount * N;
    const turns = slots.map((name, k) => ({ turn: k + 1, name, gain: pot * disc(k) - pvPaid }));
    const people = new Map();
    for (const t of turns) {
      const p = people.get(t.name) || { name: t.name, shares: 0, gain: 0, turns: [] };
      p.shares++; p.gain += t.gain; p.turns.push(t.turn); people.set(t.name, p);
    }
    return { pot, rounds: N, paidPerShare: amount * N, turns, people: [...people.values()] };
  }

  const spec = {
    inputs: [
      { id: 'members', label: 'Members in payout order (one per line; list a name twice for two shares)', type: 'textarea', rows: 8,
        value: 'Ayesha\nBilal\nFatima\nHamza\nSana\nUsman\nZainab\nAli\nMaryam\nAyesha' },
      { id: 'amount', label: 'Each share pays per round (Rs)', type: 'number', value: '20,000' },
      { id: 'every', label: 'A round every', type: 'select', value: 'month', options: [{ value: 'month', label: 'Month' }, { value: 'fortnight', label: 'Two weeks' }, { value: 'week', label: 'Week' }] },
      { id: 'start', label: 'First payout date', type: 'date', value: '2027-01-05' },
      { id: 'rate', label: 'What money could earn elsewhere (% per year) for the fairness check', type: 'number', value: '12', help: 'A savings rate or inflation. 0 shows that everyone gets back exactly what they paid.' }
    ],
    compute(v) {
      const slots = L.lines(v.members).map(s => s.trim()).filter(Boolean);
      if (slots.length < 2) L.fail('List at least two members (one per line).');
      if (slots.length > 200) L.fail('A committee can have at most 200 shares here.');
      if (slots.some(s => s.length > 60)) L.fail('Keep each member name under 60 characters.');
      const amount = L.num(v.amount, 'Amount per share', { positive: true, max: 1e10 });
      if (!PER_YEAR[v.every]) L.fail('Choose how often a round happens.');
      const start = L.parseDate(v.start, 'First payout date');
      const rate = L.num(v.rate, 'Yearly rate for the fairness check', { min: 0, max: 100 });
      const r = plan(slots, amount, rate, v.every);
      const first = r.turns[0], last = r.turns[r.turns.length - 1];
      const multi = r.people.filter(p => p.shares > 1);
      const money = x => (Math.abs(x) < 0.5 ? 'Rs 0' : (x < 0 ? 'loses Rs ' : 'gains Rs ') + L.fmt(Math.abs(x), 0));
      const items = [
        { label: 'Pot each round', value: 'Rs ' + L.fmt(r.pot, 0), highlight: true },
        { label: 'Rounds', value: `${r.rounds}, from ${L.formatDate(start)} to ${L.formatDate(roundDate(start, r.rounds - 1, v.every))}` },
        { label: 'Each share pays in total', value: 'Rs ' + L.fmt(r.paidPerShare, 0) + ' and receives the same' },
        { label: `First turn (${first.name}) in today's money`, value: money(first.gain) },
        { label: `Last turn (${last.name}) in today's money`, value: money(last.gain) },
        { label: 'Total collected over all rounds', value: `Rs ${L.fmt(r.pot * r.rounds, 0)}, all of it paid out` }
      ];
      for (const p of multi) items.push({ label: `${p.name} (${p.shares} shares)`, value: `turns ${p.turns.join(', ')}, pays Rs ${L.fmt(amount * p.shares, 0)} a round, ${money(p.gain)} overall` });
      return {
        items,
        table: { caption: 'Payout schedule', columns: ['Turn', 'Date', 'Receives', 'Pot (Rs)', `Gain or loss at ${L.fmtSmart(rate, 2)}% a year`],
          rows: r.turns.map(t => [t.turn, L.formatDate(roundDate(start, t.turn - 1, v.every)), t.name, L.fmt(r.pot, 0), money(t.gain)]) },
        note: 'Payments and the payout happen on the same date each round. In cash terms a committee is always fair; in today\'s money early turns get an interest-free loan and late turns lend theirs. Members can agree to draw lots, or give the last turns first pick next time.'
      };
    }
  };
  return { meta, spec, plan };
});
