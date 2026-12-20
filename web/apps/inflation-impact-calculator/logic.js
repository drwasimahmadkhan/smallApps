(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'inflation-impact-calculator', name: 'Inflation Impact Calculator', tagline: "What today's money will be worth after years of inflation",
    features: ['Future cost of the same things', 'Buying power of your money today', 'Year by year table'] };
  function impact(amount, ratePct, years) {
    const f = Math.pow(1 + ratePct / 100, years);
    return { futureCost: amount * f, buyingPower: amount / f, lossPct: (1 - 1 / f) * 100 };
  }
  const spec = {
    inputs: [
      { id: 'amount', label: 'Amount today', type: 'number', value: '100,000' },
      { id: 'rate', label: 'Average inflation per year (%)', type: 'number', value: '10' },
      { id: 'years', label: 'Years', type: 'number', value: '10' }
    ],
    compute(v) {
      const a = L.num(v.amount, 'Amount', { positive: true });
      const r = L.num(v.rate, 'Inflation', { min: -20, max: 200 });
      if (a > 1e15) L.fail('Amount is too large; enter at most 1,000,000,000,000,000.');
      const y = L.num(v.years, 'Years', { integer: true, min: 1, max: 100 });
      const res = impact(a, r, y);
      const rows = [];
      for (let i = 1; i <= y; i++) { const x = impact(a, r, i); rows.push([i, L.fmt(x.futureCost), L.fmt(x.buyingPower)]); }
      return {
        items: [
          { label: 'Same things will cost', value: L.fmt(res.futureCost) },
          { label: 'Your ' + L.fmt(a, 0) + ' will buy what costs today', value: L.fmt(res.buyingPower) },
          res.lossPct >= 0 ? { label: 'Buying power lost', value: L.pct(res.lossPct, 1) } : { label: 'Buying power gained (deflation)', value: L.pct(-res.lossPct, 1) },
          { label: 'Prices double in', value: r > 0 ? L.fmt(Math.log(2) / Math.log(1 + r / 100), 1) + ' years' : r < 0 ? 'never (prices fall each year)' : 'never (no inflation)' }
        ],
        table: { caption: 'Year by year', columns: ['Year', 'Cost of the same things', 'Value of your money today'], rows }
      };
    }
  };
  return { meta, spec, impact };
});
