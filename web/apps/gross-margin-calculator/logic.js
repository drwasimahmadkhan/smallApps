(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'gross-margin-calculator',
    name: 'Gross Margin Calculator',
    tagline: 'Gross margin by product',
    features: ['Revenue, cost of goods and gross profit per product', 'Margin % for each product and the whole range', 'Each product\'s share of total gross profit', 'Flags products sold at a loss']
  };

  const blank = x => x === undefined || x === null || String(x).trim() === '';

  function product(units, price, cost) {
    const revenue = units * price, cogs = units * cost, profit = revenue - cogs;
    return { revenue, cogs, profit, margin: revenue > 0 ? profit / revenue : null };
  }

  const spec = {
    inputs: [
      { id: 'products', label: 'Products', type: 'rows', rowName: 'product', wide: true,
        columns: [{ id: 'name', label: 'Product' }, { id: 'units', label: 'Units sold', type: 'number' }, { id: 'price', label: 'Selling price per unit', type: 'number' }, { id: 'cost', label: 'Cost per unit', type: 'number' }],
        value: [
          { name: 'Tea (1 kg)', units: '100', price: '500', cost: '300' },
          { name: 'Biscuits', units: '200', price: '100', cost: '80' },
          { name: 'Cooking oil', units: '50', price: '600', cost: '540' }
        ] },
      { id: 'sort', label: 'Order the table by', type: 'select', value: 'list', options: [{ value: 'list', label: 'As listed' }, { value: 'margin', label: 'Highest margin first' }, { value: 'profit', label: 'Most gross profit first' }] },
      { id: 'target', label: 'Target margin to flag (%) (optional)', type: 'number', value: '25' }
    ],
    compute(v) {
      const sort = L.choice({ list: 'list', margin: 'margin', profit: 'profit' }, v.sort, 'order');
      const target = blank(v.target) ? null : L.num(v.target, 'Target margin', { min: -100, max: 100 });
      const list = [];
      (v.products || []).forEach((r, i) => {
        if (['name', 'units', 'price', 'cost'].every(k => blank(r[k]))) return;
        const name = String(r.name || '').trim() || `Product ${i + 1}`;
        const units = L.num(r.units, `${name} units sold`, { min: 0, max: 1e10 });
        const price = L.num(r.price, `${name} selling price`, { min: 0, max: 1e11 });
        const cost = L.num(r.cost, `${name} cost`, { min: 0, max: 1e11 });
        list.push({ name, units, price, cost, ...product(units, price, cost) });
      });
      if (!list.length) L.fail('Add at least one product.');
      const revenue = L.sum(list.map(p => p.revenue)), cogs = L.sum(list.map(p => p.cogs)), profit = revenue - cogs;
      const shown = list.slice();
      const key = p => (sort === 'margin' ? (p.margin === null ? -Infinity : p.margin) : p.profit);
      if (sort !== 'list') shown.sort((a, b) => key(b) - key(a));
      const below = target === null ? [] : list.filter(p => p.margin !== null && p.margin * 100 < target);
      const losing = list.filter(p => p.profit < 0);
      const items = [
        { label: 'Overall gross margin', value: revenue > 0 ? L.pct(profit / revenue * 100) : '—' },
        { label: 'Total revenue', value: L.fmt(revenue) },
        { label: 'Total cost of goods sold', value: L.fmt(cogs) },
        { label: profit >= 0 ? 'Total gross profit' : 'Total gross loss', value: L.fmt(Math.abs(profit)) }
      ];
      if (target !== null) items.push({ label: `Below ${L.fmtSmart(target)}% margin`, value: below.length ? below.map(p => p.name).join(', ') : 'none' });
      if (losing.length) items.push({ label: 'Sold at a loss', value: losing.map(p => p.name).join(', ') });
      return {
        items,
        table: {
          caption: 'Gross margin by product',
          columns: ['Product', 'Revenue', 'Cost of goods', 'Gross profit', 'Margin', 'Share of gross profit'],
          rows: shown.map(p => [p.name, L.fmt(p.revenue), L.fmt(p.cogs), L.fmt(p.profit), p.margin === null ? '—' : L.pct(p.margin * 100), profit > 0 ? L.pct(p.profit / profit * 100, 1) : '—'])
        },
        bars: shown.map(p => ({ label: p.name, value: p.margin === null ? 0 : Math.max(0, p.margin * 100), max: 100, display: p.margin === null ? '—' : L.pct(p.margin * 100, 1) })),
        note: 'Gross margin = (revenue − cost of goods) ÷ revenue. The overall margin is weighted by sales, so it is not the average of the product margins. Rent, salaries and other overheads are not included.'
      };
    }
  };
  return { meta, spec, product };
});
