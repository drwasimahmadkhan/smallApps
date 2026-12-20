(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'conversion-rate-calculator',
    name: 'Conversion Rate Calculator',
    tagline: 'Visitors to sales conversion',
    features: ['Overall conversion from visitors to sales', 'Step-by-step funnel with drop-off at each stage', 'Average order value and revenue per visitor', 'Extra sales and revenue at a target conversion rate']
  };

  const blank = x => x === undefined || x === null || String(x).trim() === '';

  /** stages: [{name, count}] from widest (visitors) to narrowest (sales). */
  function funnel(stages) {
    return stages.map((s, i) => {
      const prev = i ? stages[i - 1].count : s.count;
      return { name: s.name, count: s.count, fromPrev: prev > 0 ? s.count / prev : 0, fromTop: stages[0].count > 0 ? s.count / stages[0].count : 0, dropped: prev - s.count };
    });
  }

  const spec = {
    inputs: [
      { id: 'visitors', label: 'Visitors', type: 'number', value: '10,000' },
      { id: 'steps', label: 'Middle steps (optional)', type: 'rows', rowName: 'step', wide: true, help: 'Steps between visiting and buying, widest first, e.g. added to cart, reached checkout.',
        columns: [{ id: 'name', label: 'Step' }, { id: 'count', label: 'People', type: 'number' }],
        value: [{ name: 'Added to cart', count: '1,200' }, { name: 'Reached checkout', count: '400' }] },
      { id: 'sales', label: 'Sales (orders)', type: 'number', value: '250' },
      { id: 'revenue', label: 'Revenue from these sales (optional)', type: 'number', value: '1,000,000' },
      { id: 'target', label: 'Target conversion rate (%) (optional)', type: 'number', value: '3' }
    ],
    compute(v) {
      const visitors = L.num(v.visitors, 'Visitors', { min: 1, max: 1e11, integer: true });
      const sales = L.num(v.sales, 'Sales', { min: 0, max: 1e11, integer: true });
      const stages = [{ name: 'Visitors', count: visitors }];
      (v.steps || []).forEach((r, i) => {
        if (blank(r.name) && blank(r.count)) return;
        const name = String(r.name || '').trim() || `Step ${i + 1}`;
        stages.push({ name, count: L.num(r.count, `${name} people`, { min: 0, max: 1e11, integer: true }) });
      });
      stages.push({ name: 'Sales', count: sales });
      for (let i = 1; i < stages.length; i++) {
        if (stages[i].count > stages[i - 1].count) L.fail(`${stages[i].name} (${L.fmt(stages[i].count, 0)}) cannot be more than ${stages[i - 1].name} (${L.fmt(stages[i - 1].count, 0)}). List steps from widest to narrowest.`);
      }
      const revenue = blank(v.revenue) ? null : L.num(v.revenue, 'Revenue', { min: 0, max: 1e13 });
      const target = blank(v.target) ? null : L.num(v.target, 'Target conversion rate', { min: 0, max: 100 });
      const rate = sales / visitors;
      const f = funnel(stages);
      const items = [
        { label: 'Conversion rate', value: L.pct(rate * 100) },
        { label: 'Visitors per sale', value: sales > 0 ? L.fmt(visitors / sales, 1) : 'no sales yet' },
        { label: 'Visitors who did not buy', value: L.fmt(visitors - sales, 0) }
      ];
      const aov = revenue !== null && sales > 0 ? revenue / sales : null;
      if (revenue !== null) {
        if (revenue > 0 && sales === 0) L.fail('Revenue is entered but sales are 0. Enter the number of sales.');
        items.push({ label: 'Average order value', value: aov === null ? '—' : L.fmt(aov) });
        items.push({ label: 'Revenue per visitor', value: L.fmt(revenue / visitors) });
      }
      if (target !== null) {
        const targetSales = Math.round(visitors * target / 100);
        const extra = targetSales - sales;
        items.push({ label: `Sales at ${L.fmtSmart(target)}% conversion`, value: L.fmt(targetSales, 0) + (extra >= 0 ? ` (${L.fmt(extra, 0)} more)` : ` (${L.fmt(-extra, 0)} fewer)`) });
        if (aov !== null) items.push({ label: `Revenue at ${L.fmtSmart(target)}% conversion`, value: L.fmt(targetSales * aov) });
      }
      let worst = null;
      for (let i = 1; i < f.length; i++) if (!worst || f[i].fromPrev < worst.fromPrev) worst = f[i];
      return {
        items,
        table: {
          caption: 'Funnel',
          columns: ['Stage', 'People', 'Kept from previous step', 'Of all visitors', 'Dropped here'],
          rows: f.map((s, i) => [s.name, L.fmt(s.count, 0), i ? L.pct(s.fromPrev * 100) : '—', L.pct(s.fromTop * 100), i ? L.fmt(s.dropped, 0) : '—'])
        },
        note: f.length > 2 ? `The weakest step is "${worst.name}", where ${L.pct(worst.fromPrev * 100)} of people carry on from the step before.` : 'Add middle steps (such as added to cart) to see where people drop off.'
      };
    }
  };
  return { meta, spec, funnel };
});
