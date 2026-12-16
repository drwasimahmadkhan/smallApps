(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'profit-margin-calculator', name: 'Profit Margin Calculator', tagline: 'Margin, markup and price from cost and target margin',
    features: ['Margin and markup from cost and price', 'Price needed for a target margin', 'Explains why margin and markup differ', 'Optional sales tax on top'] };
  function fromPrice(cost, price) { return { profit: price - cost, margin: (price - cost) / price, markup: cost ? (price - cost) / cost : Infinity }; }
  function priceForMargin(cost, margin) { if (margin >= 1) L.fail('A margin must be below 100%.'); return cost / (1 - margin); }
  const spec = {
    inputs: [
      { id: 'mode', label: 'I know', type: 'select', value: 'price', options: [{ value: 'price', label: 'Cost and selling price' }, { value: 'margin', label: 'Cost and the margin I want' }, { value: 'markup', label: 'Cost and the markup I want' }] },
      { id: 'cost', label: 'Cost', type: 'number', value: '800' },
      { id: 'price', label: 'Selling price (before tax)', type: 'number', value: '1,000' },
      { id: 'pct', label: 'Margin or markup (%)', type: 'number', value: '25' },
      { id: 'tax', label: 'Sales tax to add (%)', type: 'number', value: '0' }
    ],
    compute(v) {
      const cost = L.num(v.cost, 'Cost', { min: 0, max: 1e15 });
      if (!['price', 'margin', 'markup'].includes(v.mode)) L.fail('Choose what you know.');
      let price;
      if (v.mode === 'price') price = L.num(v.price, 'Selling price', { positive: true });
      else if (v.mode === 'margin') price = priceForMargin(cost, L.num(v.pct, 'Margin', { min: -1000, max: 99.99 }) / 100);
      else price = cost * (1 + L.num(v.pct, 'Markup', { min: -100 }) / 100);
      if (price <= 0) L.fail('The selling price works out to zero or less.');
      const r = fromPrice(cost, price);
      const tax = String(v.tax === undefined ? '' : v.tax).trim() === '' ? 0 : L.num(v.tax, 'Sales tax', { min: 0, max: 100 });
      const items = [{ label: 'Selling price', value: L.fmt(price), highlight: v.mode !== 'price' }, { label: r.profit >= 0 ? 'Profit' : 'Loss', value: L.fmt(Math.abs(r.profit)) },
        { label: 'Margin (of price)', value: L.pct(r.margin * 100), highlight: v.mode === 'price' }, { label: 'Markup (on cost)', value: isFinite(r.markup) ? L.pct(r.markup * 100) : 'n/a' }];
      if (tax > 0) items.push({ label: `Price with ${L.fmtSmart(tax)}% tax`, value: L.fmt(price * (1 + tax / 100)) });
      return { items, note: 'Margin is profit ÷ price. Markup is profit ÷ cost. A 25% markup is only a 20% margin.' };
    }
  };
  return { meta, spec, fromPrice, priceForMargin };
});
