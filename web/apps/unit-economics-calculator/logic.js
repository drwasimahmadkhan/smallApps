(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'unit-economics-calculator',
    name: 'Unit Economics Calculator',
    tagline: 'Revenue, cost and margin per unit',
    features: ['Variable costs per unit as amounts or % of price', 'Contribution margin per unit and as %', 'Break-even units for your fixed costs', 'Full cost and profit per unit at your sales volume']
  };

  const blank = x => x === undefined || x === null || String(x).trim() === '';

  /** costs: [{name, amount, kind: 'amount' | 'pct'}]; pct costs are a share of the price. */
  function unitEconomics(price, costs, fixed, units) {
    const lines = costs.map(c => ({ name: c.name, value: c.kind === 'pct' ? price * c.amount / 100 : c.amount }));
    const variable = L.sum(lines.map(l => l.value));
    const contribution = price - variable;
    const breakEven = contribution > 0 ? fixed / contribution : null;
    const profit = units * contribution - fixed;
    return { lines, variable, contribution, cmPct: price > 0 ? contribution / price : null, breakEven, profit,
      fullCost: units > 0 ? variable + fixed / units : null, profitPerUnit: units > 0 ? profit / units : null };
  }

  const spec = {
    inputs: [
      { id: 'price', label: 'Selling price per unit', type: 'number', value: '1,000' },
      { id: 'costs', label: 'Variable costs per unit', type: 'rows', rowName: 'cost', wide: true,
        columns: [{ id: 'name', label: 'Cost' }, { id: 'amount', label: 'Amount', type: 'number' },
          { id: 'kind', label: 'Is', type: 'select', value: 'amount', options: [{ value: 'amount', label: 'An amount per unit' }, { value: 'pct', label: '% of the price' }] }],
        value: [
          { name: 'Materials', amount: '400', kind: 'amount' },
          { name: 'Packaging', amount: '50', kind: 'amount' },
          { name: 'Delivery', amount: '150', kind: 'amount' },
          { name: 'Payment fee', amount: '2', kind: 'pct' }
        ] },
      { id: 'fixed', label: 'Fixed costs per month (rent, salaries)', type: 'number', value: '190,000' },
      { id: 'units', label: 'Units sold per month', type: 'number', value: '800' }
    ],
    compute(v) {
      const price = L.num(v.price, 'Selling price', { min: 0, max: 1e11 });
      const costs = [];
      (v.costs || []).forEach((r, i) => {
        if (blank(r.name) && blank(r.amount)) return;
        const name = String(r.name || '').trim() || `Cost ${i + 1}`;
        const kind = L.choice({ amount: 'amount', pct: 'pct' }, blank(r.kind) ? 'amount' : r.kind, `type for ${name}`);
        costs.push({ name, kind, amount: L.num(r.amount, `${name} amount`, kind === 'pct' ? { min: 0, max: 100 } : { min: 0, max: 1e11 }) });
      });
      const fixed = blank(v.fixed) ? 0 : L.num(v.fixed, 'Fixed costs', { min: 0, max: 1e13 });
      const units = L.num(v.units, 'Units sold', { min: 0, max: 1e10, integer: true });
      const u = unitEconomics(price, costs, fixed, units);
      const items = [
        { label: 'Contribution margin per unit', value: L.fmt(u.contribution) },
        { label: 'Contribution margin %', value: u.cmPct === null ? '—' : L.pct(u.cmPct * 100) },
        { label: 'Variable cost per unit', value: L.fmt(u.variable) },
        { label: 'Break-even units per month', value: u.breakEven === null ? 'never: the price does not cover variable costs' : L.fmt(Math.ceil(u.breakEven - 1e-9), 0) },
        { label: u.profit >= 0 ? 'Monthly profit at this volume' : 'Monthly loss at this volume', value: L.fmt(Math.abs(u.profit)) },
        { label: 'Full cost per unit (with fixed costs)', value: u.fullCost === null ? '—' : L.fmt(u.fullCost) },
        { label: 'Profit per unit (after fixed costs)', value: u.profitPerUnit === null ? '—' : L.fmt(u.profitPerUnit) }
      ];
      const rows = [['Selling price', L.fmt(price), '100.00%']]
        .concat(u.lines.map(l => [l.name, '−' + L.fmt(l.value), price > 0 ? L.pct(l.value / price * 100) : '—']))
        .concat([['Contribution margin', L.fmt(u.contribution), u.cmPct === null ? '—' : L.pct(u.cmPct * 100)]]);
      if (units > 0) rows.push(['Share of fixed costs', '−' + L.fmt(fixed / units), price > 0 ? L.pct(fixed / units / price * 100) : '—'], ['Profit per unit', L.fmt(u.profitPerUnit), price > 0 ? L.pct(u.profitPerUnit / price * 100) : '—']);
      return {
        items,
        table: { caption: 'One unit, line by line', columns: ['Line', 'Amount', '% of price'], rows },
        note: 'Contribution margin = price − variable costs; it is what each sale adds towards fixed costs. Break-even units = fixed costs ÷ contribution margin, rounded up.'
      };
    }
  };
  return { meta, spec, unitEconomics };
});
