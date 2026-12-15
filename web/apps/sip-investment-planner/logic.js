(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'sip-investment-planner', name: 'SIP Investment Planner', tagline: 'Future value of a monthly investment plan at an expected return',
    features: ['Monthly investment with optional yearly step-up', 'Year-by-year growth table', 'Shows amount invested vs gains'] };
  /** Year-end balances for monthly deposits made at the start of each month. */
  function project(monthly, annualPct, years, stepUpPct) {
    const r = annualPct / 1200;
    let bal = 0, invested = 0, dep = monthly;
    const rows = [];
    for (let y = 1; y <= years; y++) {
      for (let m = 0; m < 12; m++) { bal = (bal + dep) * (1 + r); invested += dep; }
      rows.push({ year: y, deposit: dep, invested, balance: bal });
      dep *= 1 + stepUpPct / 100;
    }
    return rows;
  }
  const spec = {
    inputs: [
      { id: 'monthly', label: 'Monthly investment', type: 'number', value: '10,000' },
      { id: 'rate', label: 'Expected annual return (%)', type: 'number', value: '12' },
      { id: 'years', label: 'Years', type: 'number', value: '10' },
      { id: 'step', label: 'Yearly increase in investment (%)', type: 'number', value: '0', help: 'Step-up: raise your monthly amount every year, e.g. 10%.' }
    ],
    compute(v) {
      const m = L.num(v.monthly, 'Monthly investment', { positive: true });
      const rate = L.num(v.rate, 'Expected return', { min: -50, max: 100 });
      const years = L.num(v.years, 'Years', { integer: true, min: 1, max: 60 });
      const step = L.num(v.step, 'Yearly increase', { min: 0, max: 100 });
      const rows = project(m, rate, years, step);
      const last = rows[rows.length - 1];
      return {
        items: [{ label: 'Value after ' + years + ' years', value: L.fmt(last.balance) }, { label: 'Amount invested', value: L.fmt(last.invested) }, { label: 'Estimated gains', value: L.fmt(last.balance - last.invested) }],
        bars: [{ label: 'Invested', value: last.invested, display: L.fmt(last.invested, 0) }, { label: 'Gains', value: last.balance - last.invested, display: L.fmt(last.balance - last.invested, 0) }],
        table: { caption: 'Year by year', columns: ['Year', 'Monthly amount', 'Total invested', 'Value'], rows: rows.map(r => [r.year, L.fmt(r.deposit), L.fmt(r.invested), L.fmt(r.balance)]) },
        note: 'Returns are not guaranteed; this assumes the same return every month.'
      };
    }
  };
  return { meta, spec, project };
});
