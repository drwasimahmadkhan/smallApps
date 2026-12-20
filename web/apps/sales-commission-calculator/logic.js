(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'sales-commission-calculator',
    name: 'Sales Commission Calculator',
    tagline: 'Tiered commission on sales',
    features: ['Tiers you define: sales from an amount earn a rate', 'Marginal (each slice at its rate) or whole-amount-at-top-tier', 'Several salespeople at once with base pay', 'Effective rate and tier-by-tier breakdown']
  };

  const blank = x => x === undefined || x === null || String(x).trim() === '';

  function readTiers(rows) {
    const tiers = [];
    (rows || []).forEach((r, i) => {
      if (blank(r.from) && blank(r.rate)) return;
      tiers.push({ from: L.num(r.from, `Tier ${i + 1} "sales from"`, { min: 0, max: 1e13 }), rate: L.num(r.rate, `Tier ${i + 1} rate`, { min: 0, max: 100 }) });
    });
    if (!tiers.length) L.fail('Add at least one commission tier.');
    for (let i = 1; i < tiers.length; i++) if (tiers[i].from <= tiers[i - 1].from) L.fail(`Tier ${i + 1} must start above tier ${i} (list tiers from lowest to highest).`);
    if (tiers[0].from !== 0) tiers.unshift({ from: 0, rate: 0 }); // nothing is earned below the first tier
    return tiers;
  }

  /**
   * marginal: each slice of sales earns its own tier's rate (like tax slabs).
   * whole:    once sales reach a tier, all sales earn that tier's rate.
   */
  function commission(sales, tiers, method) {
    if (method === 'whole') {
      let t = tiers[0];
      for (const x of tiers) if (sales >= x.from) t = x;
      return { amount: sales * t.rate / 100, parts: [{ from: t.from, rate: t.rate, slice: sales, amount: sales * t.rate / 100 }] };
    }
    const parts = tiers.map((t, i) => {
      const to = i + 1 < tiers.length ? tiers[i + 1].from : Infinity;
      const slice = Math.max(0, Math.min(sales, to) - t.from);
      return { from: t.from, rate: t.rate, slice, amount: slice * t.rate / 100 };
    });
    return { amount: L.sum(parts.map(p => p.amount)), parts };
  }

  const spec = {
    inputs: [
      { id: 'reps', label: 'Salespeople', type: 'rows', rowName: 'salesperson', wide: true,
        columns: [{ id: 'name', label: 'Name' }, { id: 'sales', label: 'Sales this period', type: 'number' }, { id: 'base', label: 'Base pay', type: 'number' }],
        value: [{ name: 'Ahmed', sales: '1,200,000', base: '40,000' }, { name: 'Fatima', sales: '450,000', base: '40,000' }] },
      { id: 'tiers', label: 'Commission tiers', type: 'rows', rowName: 'tier', wide: true,
        columns: [{ id: 'from', label: 'Sales from', type: 'number' }, { id: 'rate', label: 'Rate (%)', type: 'number' }],
        value: [{ from: '0', rate: '2' }, { from: '500,000', rate: '4' }, { from: '1,000,000', rate: '6' }] },
      { id: 'method', label: 'How tiers apply', type: 'select', value: 'marginal', options: [
        { value: 'marginal', label: 'Each slice at its own rate (marginal)' }, { value: 'whole', label: 'All sales at the highest tier reached' }] }
    ],
    compute(v) {
      const method = L.choice({ marginal: 'marginal', whole: 'whole' }, v.method, 'way tiers apply');
      const tiers = readTiers(v.tiers);
      const reps = [];
      (v.reps || []).forEach((r, i) => {
        if (blank(r.name) && blank(r.sales) && blank(r.base)) return;
        const name = String(r.name || '').trim() || `Salesperson ${i + 1}`;
        const sales = L.num(r.sales, `${name}'s sales`, { min: 0, max: 1e13 });
        const base = blank(r.base) ? 0 : L.num(r.base, `${name}'s base pay`, { min: 0, max: 1e11 });
        reps.push({ name, sales, base, c: commission(sales, tiers, method) });
      });
      if (!reps.length) L.fail('Add at least one salesperson with sales.');
      const totalSales = L.sum(reps.map(r => r.sales)), totalComm = L.sum(reps.map(r => r.c.amount)), totalBase = L.sum(reps.map(r => r.base));
      const rows = reps.map(r => [r.name, L.fmt(r.sales), L.fmt(r.c.amount), r.sales > 0 ? L.pct(r.c.amount / r.sales * 100) : '—', L.fmt(r.base + r.c.amount)]);
      if (reps.length > 1) rows.push(['Total', L.fmt(totalSales), L.fmt(totalComm), totalSales > 0 ? L.pct(totalComm / totalSales * 100) : '—', L.fmt(totalBase + totalComm)]);
      const first = reps[0];
      return {
        items: [
          { label: 'Total commission', value: L.fmt(totalComm) },
          { label: 'Total sales', value: L.fmt(totalSales) },
          { label: 'Average commission rate', value: totalSales > 0 ? L.pct(totalComm / totalSales * 100) : '—' },
          { label: 'Total pay (base + commission)', value: L.fmt(totalBase + totalComm) },
          { label: `${first.name}: tier breakdown`, value: first.c.parts.filter(p => p.slice > 0).map(p => `${L.fmt(p.slice, 0)} × ${L.fmtSmart(p.rate)}% = ${L.fmt(p.amount)}`).join('; ') || 'no sales' }
        ],
        table: { caption: 'Commission by salesperson', columns: ['Name', 'Sales', 'Commission', 'Effective rate', 'Total pay'], rows },
        note: method === 'marginal'
          ? 'Marginal: each slice of sales earns its own tier rate, so crossing a tier never lowers pay.'
          : 'All sales at the top tier reached: crossing a tier raises the rate on every sale, so pay jumps at each tier.'
      };
    }
  };
  return { meta, spec, readTiers, commission };
});
