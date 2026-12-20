(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'car-loan-calculator', name: 'Car Loan Calculator', tagline: 'Car financing installment with down payment and trade-in',
    features: ['Monthly installment after down payment and trade-in', 'Total interest and total cost', 'Insurance and processing fee included if you add them', 'Down payment as amount or %'] };
  function loan(price, down, tradeIn, rate, months) {
    const principal = price - down - tradeIn;
    if (principal <= 0) L.fail('The down payment and trade-in already cover the price.');
    const emi = L.pmt(rate / 1200, months, principal);
    return { principal, emi, interest: emi * months - principal };
  }
  const spec = {
    inputs: [
      { id: 'price', label: 'Car price', type: 'number', value: '6,500,000' },
      { id: 'down', label: 'Down payment', type: 'number', value: '30' },
      { id: 'downType', label: 'Down payment is', type: 'select', value: 'pct', options: [{ value: 'pct', label: 'Percent of price' }, { value: 'amt', label: 'An amount' }] },
      { id: 'trade', label: 'Trade-in value of old car', type: 'number', value: '0' },
      { id: 'rate', label: 'Interest rate per year (%)', type: 'number', value: '16' },
      { id: 'years', label: 'Loan length (years)', type: 'select', value: '5', options: ['1', '2', '3', '4', '5', '6', '7'].map(y => ({ value: y, label: y + (y === '1' ? ' year' : ' years') })) },
      { id: 'yearly', label: 'Insurance per year (optional)', type: 'number', value: '' },
      { id: 'fee', label: 'One-time processing fee (optional)', type: 'number', value: '' }
    ],
    compute(v) {
      const opt = (x, label) => (x === undefined || x === null || String(x).trim() === '') ? 0 : L.num(x, label, { min: 0, max: 1e13 });
      const price = L.num(v.price, 'Car price', { positive: true, max: 1e13 });
      const downType = L.choice({ pct: 'pct', amt: 'amt' }, v.downType, 'way to give the down payment (percent or amount)');
      const dIn = L.num(v.down, 'Down payment', { min: 0, max: 1e13 });
      const down = downType === 'pct' ? (dIn > 100 ? L.fail('Down payment percent must be 100 or less.') : price * dIn / 100) : dIn;
      const years = L.choice({ 1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7 }, String(v.years), 'loan length of 1 to 7 years');
      const months = years * 12;
      const r = loan(price, down, opt(v.trade, 'Trade-in value'), L.num(v.rate, 'Interest rate', { min: 0, max: 60 }), months);
      const ins = opt(v.yearly, 'Insurance per year'), fee = opt(v.fee, 'Processing fee');
      const items = [{ label: 'Monthly installment', value: L.fmt(r.emi), highlight: true }];
      if (ins) items.push({ label: 'Monthly with insurance', value: L.fmt(r.emi + ins / 12) });
      items.push({ label: 'Loan amount', value: L.fmt(r.principal) }, { label: 'Down payment', value: L.fmt(down) }, { label: 'Total interest', value: L.fmt(r.interest) },
        { label: 'Total you pay for the car', value: L.fmt(price + r.interest + fee + ins * years) });
      return { items, note: 'Uses the reducing-balance method. If a dealer quotes a flat rate, the true yearly rate is much higher than the flat figure.' };
    }
  };
  return { meta, spec, loan };
});
