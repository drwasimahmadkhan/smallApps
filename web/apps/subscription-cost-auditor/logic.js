(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'subscription-cost-auditor', name: 'Subscription Cost Auditor', tagline: 'Total yearly spend on subscriptions and what to cut',
    features: ['Weekly, monthly, quarterly, half-yearly and yearly plans on one yearly scale', 'Cost per use from how often you really use each one', 'Flags unused subscriptions and ones above your cost-per-use limit', 'Spots overlaps, such as two video services', 'Yearly saving if you cut the flagged ones']
  };

  const NUM_RE = /^[-+]?(\d[\d,]*\.?\d*|\.\d+)$/;
  function dec(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s !== '' && !NUM_RE.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, opts);
  }

  const CYCLES = { week: { label: 'Weekly', perYear: 52 }, month: { label: 'Monthly', perYear: 12 }, quarter: { label: 'Every 3 months', perYear: 4 }, half: { label: 'Every 6 months', perYear: 2 }, year: { label: 'Yearly', perYear: 1 } };

  /** subs: [{name, cost, cycle, uses (per month or null), category}] */
  function audit(subs, maxPerUse) {
    const byCat = new Map();
    for (const s of subs) if (s.category) { const k = s.category.toLowerCase(); byCat.set(k, (byCat.get(k) || 0) + 1); }
    const rows = subs.map(s => {
      const yearly = s.cost * CYCLES[s.cycle].perYear;
      const monthly = yearly / 12;
      const perUse = s.uses === null || s.uses === 0 ? null : monthly / s.uses;
      let verdict, cut = false;
      if (s.uses === 0) { verdict = 'Cut: not used'; cut = true; }
      else if (perUse !== null && maxPerUse > 0 && perUse > maxPerUse) { verdict = `Cut: ${L.fmt(perUse)} per use is over your limit`; cut = true; }
      else if (s.category && byCat.get(s.category.toLowerCase()) > 1) verdict = `Review: ${byCat.get(s.category.toLowerCase())} subscriptions in ${s.category}`;
      else if (s.uses === null) verdict = 'Keep? (add how often you use it)';
      else verdict = 'Keep';
      return { ...s, yearly, monthly, perUse, verdict, cut };
    }).sort((a, b) => b.yearly - a.yearly || a.name.localeCompare(b.name));
    const yearly = L.sum(rows.map(r => r.yearly));
    const savings = L.sum(rows.filter(r => r.cut).map(r => r.yearly));
    return { rows, yearly, monthly: yearly / 12, savings };
  }

  const spec = {
    inputs: [
      { id: 'subs', label: 'Subscriptions', type: 'rows', rowName: 'subscription', columns: [
        { id: 'name', label: 'Name', placeholder: 'Netflix' },
        { id: 'cost', label: 'Price', type: 'number' },
        { id: 'cycle', label: 'Billed', type: 'select', value: 'month', options: Object.keys(CYCLES).map(k => ({ value: k, label: CYCLES[k].label })) },
        { id: 'uses', label: 'Times used a month (blank if unsure)', type: 'number' },
        { id: 'category', label: 'Kind (optional)', placeholder: 'Video' }],
        value: [
          { name: 'Netflix', cost: '1100', cycle: 'month', uses: '8', category: 'Video' },
          { name: 'YouTube Premium', cost: '479', cycle: 'month', uses: '20', category: 'Video' },
          { name: 'Gym', cost: '5000', cycle: 'month', uses: '2', category: 'Fitness' },
          { name: 'Cloud storage', cost: '3000', cycle: 'year', uses: '30', category: 'Storage' },
          { name: 'Digital magazine', cost: '300', cycle: 'month', uses: '0', category: 'Reading' }] },
      { id: 'limit', label: 'Most you are happy to pay per use (0 = no limit)', type: 'number', value: '500' },
      { id: 'currency', label: 'Currency label', type: 'text', value: 'Rs' }
    ],
    compute(v) {
      const limit = dec(v.limit === '' ? '0' : v.limit, 'Cost-per-use limit', { min: 0, max: 1e9 });
      const cur = String(v.currency || '').trim().slice(0, 6);
      const list = (v.subs || []).filter(s => ['name', 'cost', 'uses'].some(k => String(s[k] === undefined ? '' : s[k]).trim() !== ''));
      if (!list.length) L.fail('Add at least one subscription with a price.');
      if (list.length > 300) L.fail('Enter at most 300 subscriptions.');
      const subs = list.map((s, i) => {
        const name = String(s.name || '').trim() || `Subscription ${i + 1}`;
        const cycle = s.cycle === undefined || s.cycle === '' ? 'month' : s.cycle;
        if (!Object.prototype.hasOwnProperty.call(CYCLES, cycle)) L.fail(`${name}: choose how often it is billed.`);
        const usesText = String(s.uses === undefined ? '' : s.uses).trim();
        return {
          name, cycle,
          cost: dec(s.cost, `${name} price`, { min: 0, max: 1e10 }),
          uses: usesText === '' ? null : dec(usesText, `${name} times used`, { min: 0, max: 10000 }),
          category: String(s.category || '').trim()
        };
      });
      const a = audit(subs, limit);
      const money = n => (cur ? cur + ' ' : '') + L.fmt(n);
      const cuts = a.rows.filter(r => r.cut);
      return {
        items: [
          { label: 'Yearly spend on subscriptions', value: money(a.yearly) },
          { label: 'Per month on average', value: money(a.monthly) },
          { label: 'Yearly saving if you cut the flagged ones', value: cuts.length ? `${money(a.savings)} (${cuts.map(r => r.name).join(', ')})` : 'nothing flagged to cut' },
          { label: 'Subscriptions', value: `${a.rows.length}, of which ${cuts.length} flagged to cut` }
        ],
        bars: a.rows.map(r => ({ label: r.name, value: r.yearly, display: L.fmt(r.yearly, 0) })),
        table: {
          caption: 'Most expensive first (yearly cost)',
          columns: ['Subscription', 'Billed', 'Yearly', 'Monthly', 'Per use', 'Verdict'],
          rows: a.rows.map(r => [r.name, CYCLES[r.cycle].label, L.fmt(r.yearly), L.fmt(r.monthly), r.uses === 0 ? 'unused' : r.perUse === null ? '—' : L.fmt(r.perUse), r.verdict])
        },
        note: 'A weekly plan counts as 52 payments a year. Cost per use = monthly cost ÷ times used a month. Check each cancellation policy before you cut; yearly plans may not refund.'
      };
    }
  };
  return { meta, spec, audit };
});
