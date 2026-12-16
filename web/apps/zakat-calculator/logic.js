(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'zakat-calculator', name: 'Zakat Calculator', tagline: 'Zakat due on cash, gold, silver, stock and receivables with nisab check',
    features: ['Gold and silver by gram or tola', 'Nisab check on the silver or gold standard', 'Deducts debts due now', '2.5% of net zakatable wealth'] };
  const TOLA_G = 11.6638; // grams in one tola
  const NISAB_GOLD_G = 87.48, NISAB_SILVER_G = 612.36;

  function calc(o) {
    const goldG = o.goldUnit === 'tola' ? o.gold * TOLA_G : o.gold;
    const silverG = o.silverUnit === 'tola' ? o.silver * TOLA_G : o.silver;
    const assets = o.cash + o.business + o.receivables + o.investments + goldG * o.goldRate + silverG * o.silverRate;
    const net = Math.max(0, assets - o.debts);
    const nisab = o.standard === 'gold' ? NISAB_GOLD_G * o.goldRate : NISAB_SILVER_G * o.silverRate;
    const due = net >= nisab && nisab > 0 ? net * 0.025 : 0;
    return { assets, net, nisab, due, eligible: net >= nisab && nisab > 0, metals: goldG * o.goldRate + silverG * o.silverRate };
  }

  const spec = {
    inputs: [
      { id: 'cash', label: 'Cash and bank balance', type: 'number', value: '200,000' },
      { id: 'business', label: 'Business stock (sale value)', type: 'number', value: '0' },
      { id: 'receivables', label: 'Money owed to you (likely to be paid)', type: 'number', value: '0' },
      { id: 'investments', label: 'Shares and investments', type: 'number', value: '0' },
      { id: 'gold', label: 'Gold you own', type: 'number', value: '2' },
      { id: 'goldUnit', label: 'Gold unit', type: 'select', value: 'tola', options: ['tola', 'gram'] },
      { id: 'goldRate', label: 'Gold price per gram', type: 'number', value: '30,000', help: 'Use the current local rate for your gold\'s karat.' },
      { id: 'silver', label: 'Silver you own', type: 'number', value: '0' },
      { id: 'silverUnit', label: 'Silver unit', type: 'select', value: 'tola', options: ['tola', 'gram'] },
      { id: 'silverRate', label: 'Silver price per gram', type: 'number', value: '350' },
      { id: 'debts', label: 'Debts due now', type: 'number', value: '0' },
      { id: 'standard', label: 'Nisab standard', type: 'select', value: 'silver', options: [{ value: 'silver', label: 'Silver (612.36 g)' }, { value: 'gold', label: 'Gold (87.48 g)' }] }
    ],
    compute(v) {
      const n = (k, label) => L.num(v[k] === '' || v[k] === undefined ? 0 : v[k], label, { min: 0, max: 1e15 });
      if (!['tola', 'gram'].includes(v.goldUnit) || !['tola', 'gram'].includes(v.silverUnit)) L.fail('Choose tola or gram for gold and silver.');
      if (v.standard !== 'gold' && v.standard !== 'silver') L.fail('Choose the gold or silver nisab standard.');
      const priceKey = v.standard === 'gold' ? 'goldRate' : 'silverRate';
      if (n(priceKey, 'Price') === 0) L.fail(`Enter the ${v.standard} price per gram so the nisab can be worked out.`);
      const r = calc({ cash: n('cash', 'Cash'), business: n('business', 'Business stock'), receivables: n('receivables', 'Receivables'),
        investments: n('investments', 'Investments'), gold: n('gold', 'Gold'), goldUnit: v.goldUnit, goldRate: n('goldRate', 'Gold price'),
        silver: n('silver', 'Silver'), silverUnit: v.silverUnit, silverRate: n('silverRate', 'Silver price'), debts: n('debts', 'Debts'), standard: v.standard });
      return {
        items: [
          { label: 'Zakat due', value: L.fmt(r.due) },
          { label: 'Net zakatable wealth', value: L.fmt(r.net) },
          { label: 'Nisab threshold', value: L.fmt(r.nisab) },
          { label: 'Above nisab?', value: r.eligible ? 'Yes' : 'No' },
          { label: 'Total zakatable assets', value: L.fmt(r.assets) },
          { label: 'Gold and silver value', value: L.fmt(r.metals) }
        ],
        note: 'Zakat is due when wealth at or above nisab has been held for one lunar year. Ask a scholar for special cases.'
      };
    }
  };
  return { meta, spec, calc, TOLA_G };
});
