(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'startup-cost-calculator',
    name: 'Startup Cost Calculator',
    tagline: 'One-time and monthly startup costs',
    features: ['List one-time and monthly costs', 'Cash needed to open plus months of running costs', 'Contingency buffer for surprises', 'Funding gap and how many months your money lasts']
  };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const KINDS = { once: 'One-time', monthly: 'Monthly' };

  /** Totals for a list of {item, amount, kind}. */
  function plan(costs, months, contingencyPct, funds) {
    const oneTime = L.sum(costs.filter(c => c.kind === 'once').map(c => c.amount));
    const monthly = L.sum(costs.filter(c => c.kind === 'monthly').map(c => c.amount));
    const reserve = monthly * months;
    const subtotal = oneTime + reserve;
    const contingency = subtotal * contingencyPct / 100;
    const needed = subtotal + contingency;
    const left = funds - oneTime;
    const runway = monthly > 0 ? Math.max(0, left) / monthly : null;
    return { oneTime, monthly, reserve, subtotal, contingency, needed, gap: needed - funds, runway };
  }

  const spec = {
    inputs: [
      { id: 'costs', label: 'Costs', type: 'rows', rowName: 'cost', wide: true,
        columns: [{ id: 'item', label: 'Item' }, { id: 'amount', label: 'Amount', type: 'number' },
          { id: 'kind', label: 'Type', type: 'select', value: 'once', options: [{ value: 'once', label: 'One-time' }, { value: 'monthly', label: 'Monthly' }] }],
        value: [
          { item: 'Shop renovation', amount: '500,000', kind: 'once' },
          { item: 'Equipment', amount: '200,000', kind: 'once' },
          { item: 'Rent', amount: '80,000', kind: 'monthly' },
          { item: 'Salaries', amount: '120,000', kind: 'monthly' }
        ] },
      { id: 'months', label: 'Months of running costs to keep ready', type: 'number', value: '6', help: 'Many new businesses take 6 months or more before sales cover the bills.' },
      { id: 'buffer', label: 'Contingency buffer (%)', type: 'number', value: '10' },
      { id: 'funds', label: 'Money you have available', type: 'number', value: '1,500,000' }
    ],
    compute(v) {
      const costs = [];
      (v.costs || []).forEach((r, i) => {
        if (blank(r.item) && blank(r.amount)) return;
        const item = String(r.item || '').trim() || `Item ${i + 1}`;
        costs.push({ item, amount: L.num(r.amount, `${item} amount`, { min: 0, max: 1e12 }), kind: L.choice({ once: 'once', monthly: 'monthly' }, blank(r.kind) ? 'once' : r.kind, `type for ${item}`) });
      });
      if (!costs.length) L.fail('Add at least one cost.');
      const months = L.num(v.months, 'Months of running costs', { min: 0, max: 60, integer: true });
      const buffer = blank(v.buffer) ? 0 : L.num(v.buffer, 'Contingency buffer', { min: 0, max: 100 });
      const funds = blank(v.funds) ? 0 : L.num(v.funds, 'Money available', { min: 0, max: 1e13 });
      const p = plan(costs, months, buffer, funds);
      const items = [
        { label: 'Total cash needed', value: L.fmt(p.needed) },
        { label: 'One-time costs', value: L.fmt(p.oneTime) },
        { label: 'Monthly running costs', value: L.fmt(p.monthly) },
        { label: `Running costs for ${months} month${months === 1 ? '' : 's'}`, value: L.fmt(p.reserve) },
        { label: `Contingency (${L.fmtSmart(buffer)}%)`, value: L.fmt(p.contingency) },
        { label: p.gap > 0 ? 'Funding gap (still to raise)' : 'Spare money after the plan', value: L.fmt(Math.abs(p.gap)) }
      ];
      items.push({ label: 'Months your money covers after one-time costs',
        value: funds < p.oneTime ? 'none: not enough for the one-time costs' : p.runway === null ? 'no monthly costs entered' : L.fmt(p.runway, 1) });
      return {
        items,
        table: {
          caption: 'Cost list',
          columns: ['Item', 'Type', 'Amount', 'In the plan'],
          rows: costs.map(c => [c.item, KINDS[c.kind], L.fmt(c.amount), L.fmt(c.kind === 'monthly' ? c.amount * months : c.amount)])
            .concat([['Contingency', `${L.fmtSmart(buffer)}%`, '', L.fmt(p.contingency)], ['Total', '', '', L.fmt(p.needed)]])
        },
        note: 'Total = one-time costs + monthly costs × months + contingency. Months covered = (money available − one-time costs) ÷ monthly costs, before any sales come in.'
      };
    }
  };
  return { meta, spec, plan };
});
