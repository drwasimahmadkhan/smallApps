(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'loan-comparison-tool',
    name: 'Loan Comparison Tool',
    tagline: 'Compare two or three loan offers side by side',
    features: ['Reducing-balance or flat-rate offers', 'Monthly instalment, total interest and total cost with fees',
      'True yearly rate once upfront fees are counted', 'Shows the cheapest offer and how much it saves']
  };

  // L.num also reads 0x/0b forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }

  /** Monthly rate r for which an annuity on `net` over n months pays `payment`. */
  function solveRate(net, payment, n) {
    if (payment * n <= net + 1e-9) return 0;
    let lo = 0, hi = 1;
    while (L.pmt(hi, n, net) < payment && hi < 1e6) hi *= 2;
    for (let i = 0; i < 200; i++) {
      const mid = (lo + hi) / 2;
      if (L.pmt(mid, n, net) < payment) lo = mid; else hi = mid;
    }
    return (lo + hi) / 2;
  }

  /**
   * One offer. type 'reducing': interest on the balance (annuity EMI).
   * type 'flat': interest on the full amount for the whole term, split evenly.
   * fees are paid upfront, so you really receive amount - fees.
   */
  function offer(amount, ratePct, months, fees, type) {
    const emi = type === 'flat' ? (amount + amount * ratePct / 100 * months / 12) / months : L.pmt(ratePct / 1200, months, amount);
    const repaid = emi * months;
    const interest = repaid - amount;
    const cost = interest + fees;
    const apr = solveRate(amount - fees, emi, months) * 12 * 100;
    return { emi, repaid, interest, fees, cost, apr };
  }

  const spec = {
    inputs: [
      { id: 'offers', label: 'Loan offers', type: 'rows', rowName: 'offer', columns: [
        { id: 'name', label: 'Offer', placeholder: 'Bank A' },
        { id: 'amount', label: 'Loan amount', type: 'number' },
        { id: 'rate', label: 'Rate % a year', type: 'number' },
        { id: 'type', label: 'Rate type', type: 'select', value: 'reducing', options: [{ value: 'reducing', label: 'Reducing balance' }, { value: 'flat', label: 'Flat' }] },
        { id: 'months', label: 'Months', type: 'number' },
        { id: 'fees', label: 'Upfront fees', type: 'number', value: '0' }],
        value: [
          { name: 'Bank A', amount: '1,000,000', rate: '12', type: 'reducing', months: '60', fees: '0' },
          { name: 'Bank B', amount: '1,000,000', rate: '8', type: 'flat', months: '60', fees: '0' },
          { name: 'Bank C', amount: '1,000,000', rate: '11', type: 'reducing', months: '60', fees: '25,000' }
        ] }
    ],
    compute(v) {
      const raw = (v.offers || []).filter(o => ['amount', 'rate', 'months'].some(k => String(o[k] === undefined ? '' : o[k]).trim() !== ''));
      if (raw.length < 2) L.fail('Enter at least two offers to compare.');
      if (raw.length > 5) L.fail('Compare at most five offers at a time.');
      const list = raw.map((o, i) => {
        const name = String(o.name || '').trim() || `Offer ${i + 1}`;
        const amount = num(o.amount, `${name} loan amount`, { positive: true, max: 1e13 });
        const rate = num(o.rate, `${name} rate`, { min: 0, max: 100 });
        const months = num(o.months, `${name} months`, { integer: true, min: 1, max: 600 });
        const fees = String(o.fees === undefined ? '' : o.fees).trim() === '' ? 0 : num(o.fees, `${name} fees`, { min: 0 });
        if (fees >= amount) L.fail(`${name}: the fees must be less than the loan amount.`);
        const type = o.type === 'flat' ? 'flat' : o.type === 'reducing' || o.type === undefined || o.type === '' ? 'reducing' : L.fail(`${name}: choose reducing balance or flat.`);
        return Object.assign({ name, amount, rate, months, type }, offer(amount, rate, months, fees, type));
      });
      const sameAmount = list.every(o => Math.abs(o.amount - list[0].amount) < 0.005);
      const sameTerm = sameAmount && list.every(o => o.months === list[0].months);
      // With different amounts or terms, total cost is not comparable; the true rate is.
      const key = sameTerm ? (o => o.cost) : (o => o.apr);
      const sorted = list.slice().sort((a, b) => key(a) - key(b));
      const best = sorted[0], next = sorted[1];
      const items = [{ label: 'Cheapest offer', value: `${best.name} (true rate ${L.fmt(best.apr)}% a year)`, highlight: true }];
      if (sameTerm) items.push({ label: `Saves against ${next.name}`, value: L.fmt(next.cost - best.cost) + ' in interest and fees' });
      else items.push({ label: 'Ranked by', value: 'True yearly rate, because the amounts or terms differ (a longer loan costs more in total even at a lower rate)' });
      for (const o of list) items.push({ label: `${o.name} monthly instalment`, value: L.fmt(o.emi) });
      const row = (label, f) => [label].concat(list.map(f));
      return {
        items,
        table: {
          caption: 'Side by side',
          columns: [''].concat(list.map(o => o.name)),
          rows: [
            row('Loan amount', o => L.fmt(o.amount)),
            row('Quoted rate', o => `${L.fmtSmart(o.rate, 4)}% ${o.type === 'flat' ? 'flat' : 'reducing'}`),
            row('Months', o => String(o.months)),
            row('Monthly instalment', o => L.fmt(o.emi)),
            row('Total interest', o => L.fmt(o.interest)),
            row('Upfront fees', o => L.fmt(o.fees)),
            row('Total cost (interest + fees)', o => L.fmt(o.cost)),
            row('Total you pay back', o => L.fmt(o.repaid + o.fees)),
            row('True yearly rate (with fees)', o => L.fmt(o.apr) + '%')
          ]
        },
        bars: list.map(o => ({ label: o.name, value: o.cost, display: L.fmt(o.cost, 0) })),
        note: 'True yearly rate is the reducing-balance rate on the money you actually receive (amount minus fees) that gives the same instalment. Insurance, processing tax and late fees are not included.'
      };
    }
  };
  return { meta, spec, offer, solveRate };
});
