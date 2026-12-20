(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'markup-calculator', name: 'Markup Calculator', tagline: 'Markup and margin conversion',
    features: ['Selling price from cost and markup or margin', 'Markup and margin from cost and price', 'Explains the difference clearly'] };
  function fromCost(cost, pct, kind) {
    if (kind === 'margin') { if (pct >= 100) L.fail('Margin must be below 100%.'); return cost / (1 - pct / 100); }
    return cost * (1 + pct / 100);
  }
  function analyse(cost, price) {
    const profit = price - cost;
    return { profit, markup: cost ? profit / cost * 100 : NaN, margin: price ? profit / price * 100 : NaN };
  }
  const spec = {
    inputs: [
      { id: 'mode', label: 'I know', type: 'select', value: 'pct', options: [{ value: 'pct', label: 'Cost and markup or margin %' }, { value: 'price', label: 'Cost and selling price' }] },
      { id: 'cost', label: 'Cost', type: 'number', value: '800' },
      { id: 'pct', label: 'Percentage (%)', type: 'number', value: '25' },
      { id: 'kind', label: 'The percentage is', type: 'select', value: 'markup', options: [{ value: 'markup', label: 'Markup (on cost)' }, { value: 'margin', label: 'Margin (on selling price)' }] },
      { id: 'price', label: 'Selling price (if known)', type: 'number', value: '1,000' }
    ],
    compute(v) {
      const cost = L.num(v.cost, 'Cost', { min: 0, max: 1e15 });
      if (v.kind !== 'markup' && v.kind !== 'margin') L.fail('Choose markup or margin.');
      if (v.mode !== 'pct' && v.mode !== 'price') L.fail('Choose what you know: a percentage or the selling price.');
      if (v.mode === 'pct' && cost === 0) L.fail('Cost must be greater than 0 to work out a price from a markup or margin.');
      const price = v.mode === 'price' ? L.num(v.price, 'Selling price', { positive: true, max: 1e15 }) : fromCost(cost, L.num(v.pct, 'Percentage', { min: 0, max: 10000 }), v.kind);
      const r = analyse(cost, price);
      return { items: [{ label: 'Selling price', value: L.fmt(price) }, { label: r.profit >= 0 ? 'Profit' : 'Loss', value: L.fmt(Math.abs(r.profit)) },
        { label: 'Markup (profit ÷ cost)', value: cost ? L.pct(r.markup) : '—' }, { label: 'Margin (profit ÷ price)', value: L.pct(r.margin) }],
        note: 'A 25% markup is only a 20% margin. Shops often confuse the two.' };
    }
  };
  return { meta, spec, fromCost, analyse };
});
