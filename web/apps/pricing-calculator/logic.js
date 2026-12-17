(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'pricing-calculator',
    name: 'Pricing Calculator',
    tagline: 'Selling price from cost, margin and tax',
    features: ['Price for a target margin or markup', 'Marketplace or card fee taken from the price', 'Sales tax (GST) added on top', 'Rounds the shelf price up and shows the margin you really keep']
  };

  const blank = x => x === undefined || x === null || String(x).trim() === '';

  /**
   * Price before tax so that, after a fee of feePct% of that price, profit is
   * pct% of the price (margin) or pct% of the cost (markup).
   */
  function priceBeforeTax(cost, basis, pct, feePct) {
    const f = feePct / 100, p = pct / 100;
    if (basis === 'margin') {
      if (p + f >= 1) L.fail('Margin plus fee must be below 100% of the price.');
      return cost / (1 - p - f);
    }
    if (f >= 1) L.fail('The fee must be below 100% of the price.');
    return cost * (1 + p) / (1 - f);
  }

  function roundUp(x, step) { return step ? Math.ceil(Math.round(x * 1e6) / 1e6 / step) * step : x; }

  const spec = {
    inputs: [
      { id: 'cost', label: 'Cost per item', type: 'number', value: '800' },
      { id: 'extra', label: 'Extra cost per item (packing, delivery)', type: 'number', value: '200' },
      { id: 'basis', label: 'Profit target is a', type: 'select', value: 'margin', options: [{ value: 'margin', label: 'Margin (% of price)' }, { value: 'markup', label: 'Markup (% of cost)' }] },
      { id: 'pct', label: 'Target margin or markup (%)', type: 'number', value: '25' },
      { id: 'fee', label: 'Marketplace or card fee (% of price before tax)', type: 'number', value: '0', help: 'For example a marketplace commission. Leave 0 if you sell directly.' },
      { id: 'tax', label: 'Sales tax / GST (%)', type: 'number', value: '18', help: 'Example: 18% standard GST. Use 0 if you do not charge tax.' },
      { id: 'round', label: 'Round the price with tax up to', type: 'select', value: '10', options: [{ value: '0', label: 'No rounding' }, { value: '1', label: 'Nearest 1' }, { value: '10', label: 'Nearest 10' }, { value: '50', label: 'Nearest 50' }, { value: '100', label: 'Nearest 100' }] }
    ],
    compute(v) {
      const cost = L.num(v.cost, 'Cost per item', { min: 0, max: 1e12 }) + (blank(v.extra) ? 0 : L.num(v.extra, 'Extra cost', { min: 0, max: 1e12 }));
      if (cost <= 0) L.fail('Enter a cost greater than 0.');
      const basis = L.choice({ margin: 'margin', markup: 'markup' }, v.basis, 'profit target');
      const pct = L.num(v.pct, basis === 'margin' ? 'Target margin' : 'Target markup', { min: 0, max: basis === 'margin' ? 99 : 10000 });
      const fee = blank(v.fee) ? 0 : L.num(v.fee, 'Fee', { min: 0, max: 99 });
      const tax = blank(v.tax) ? 0 : L.num(v.tax, 'Sales tax', { min: 0, max: 100 });
      const step = L.choice({ 0: 0, 1: 1, 10: 10, 50: 50, 100: 100 }, String(v.round), 'rounding');

      const net = priceBeforeTax(cost, basis, pct, fee);
      const gross = net * (1 + tax / 100);
      const shelf = roundUp(gross, step);
      const shelfNet = shelf / (1 + tax / 100);
      const shelfFee = shelfNet * fee / 100;
      const profit = shelfNet - shelfFee - cost;
      const items = [
        { label: 'Selling price with tax', value: L.fmt(shelf) },
        { label: 'Price before tax', value: L.fmt(shelfNet) },
        { label: `Sales tax (${L.fmtSmart(tax)}%)`, value: L.fmt(shelf - shelfNet) },
        { label: 'Profit per item', value: L.fmt(profit) },
        { label: 'Margin you keep (of price before tax)', value: L.pct(profit / shelfNet * 100) },
        { label: 'Markup on cost', value: L.pct(profit / cost * 100) }
      ];
      if (fee > 0) items.splice(3, 0, { label: `Fee (${L.fmtSmart(fee)}%)`, value: L.fmt(shelfFee) });
      return {
        items,
        table: {
          caption: 'How the price is built',
          columns: ['Part', 'Exact target', 'After rounding'],
          rows: [
            ['Cost', L.fmt(cost), L.fmt(cost)],
            ['Fee', L.fmt(net * fee / 100), L.fmt(shelfFee)],
            ['Profit', L.fmt(net - net * fee / 100 - cost), L.fmt(profit)],
            ['Price before tax', L.fmt(net), L.fmt(shelfNet)],
            ['Tax', L.fmt(gross - net), L.fmt(shelf - shelfNet)],
            ['Price with tax', L.fmt(gross), L.fmt(shelf)]
          ]
        },
        note: 'Margin is profit ÷ price before tax; markup is profit ÷ cost. Tax is collected for the government, so it is not part of your profit.'
      };
    }
  };
  return { meta, spec, priceBeforeTax, roundUp };
});
