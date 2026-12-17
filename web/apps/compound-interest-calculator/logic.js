(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'compound-interest-calculator', name: 'Compound Interest Calculator', tagline: 'Growth of savings with monthly deposits and any compounding',
    features: ['Any compounding frequency', 'Optional monthly deposit', 'Year-by-year growth table'] };
  const FREQ = { 1: 'Yearly', 2: 'Half-yearly', 4: 'Quarterly', 12: 'Monthly', 365: 'Daily' };

  /** Simulate month by month; interest credited per compounding period. */
  function grow(principal, ratePct, years, perYear, monthlyDeposit) {
    const months = Math.round(years * 12);
    const effMonthly = Math.pow(1 + ratePct / 100 / perYear, perYear / 12) - 1;
    let bal = principal, deposits = principal;
    const yearly = [];
    for (let m = 1; m <= months; m++) {
      bal = bal * (1 + effMonthly) + monthlyDeposit;
      deposits += monthlyDeposit;
      if (m % 12 === 0 || m === months) yearly.push({ year: Math.ceil(m / 12), balance: bal, deposits });
    }
    return { balance: bal, deposits, interest: bal - deposits, yearly };
  }

  /** Effective annual rate (APY) in % for a nominal rate compounded n times a year. */
  function effectiveRate(ratePct, perYear) { return (Math.pow(1 + ratePct / 100 / perYear, perYear) - 1) * 100; }

  const spec = {
    inputs: [
      { id: 'principal', label: 'Starting amount', type: 'number', value: '100,000' },
      { id: 'deposit', label: 'Monthly deposit', type: 'number', value: '10,000' },
      { id: 'rate', label: 'Annual interest rate (%)', type: 'number', value: '10' },
      { id: 'years', label: 'Years', type: 'number', value: '10' },
      { id: 'freq', label: 'Compounding', type: 'select', value: '12', options: Object.keys(FREQ).map(k => ({ value: k, label: FREQ[k] })) }
    ],
    compute(v) {
      const P = L.num(v.principal, 'Starting amount', { min: 0, max: 1e13 });
      const D = L.num(v.deposit === undefined || v.deposit === null || String(v.deposit).trim() === '' ? '0' : v.deposit, 'Monthly deposit', { min: 0, max: 1e12 });
      const r = L.num(v.rate, 'Interest rate', { min: 0, max: 100 });
      const y = L.num(v.years, 'Years', { positive: true, max: 100 });
      if (Math.round(y * 12) < 1) L.fail('Years must cover at least one month (0.1 years or more).');
      L.choice(FREQ, String(v.freq), 'compounding frequency');
      const n = Number(v.freq);
      if (P === 0 && D === 0) L.fail('Enter a starting amount or a monthly deposit.');
      const res = grow(P, r, y, n, D);
      return {
        items: [
          { label: 'Final balance', value: L.fmt(res.balance) },
          { label: 'Total deposited', value: L.fmt(res.deposits) },
          { label: 'Interest earned', value: L.fmt(res.interest) },
          { label: 'Effective annual rate', value: L.pct(effectiveRate(r, n), 3) }
        ],
        note: 'Deposits are added at the end of each month. With yearly, half-yearly, quarterly or daily compounding, monthly deposits earn the equivalent monthly rate, so a deposit made part way through a period still earns its share of interest. Tax and Zakat deductions are not included.',
        table: { caption: 'Growth by year', columns: ['Year', 'Deposited', 'Balance'], rows: res.yearly.map(x => [x.year, L.fmt(x.deposits), L.fmt(x.balance)]) }
      };
    }
  };
  return { meta, spec, grow, effectiveRate };
});
