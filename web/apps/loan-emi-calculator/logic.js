(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'loan-emi-calculator',
    name: 'Loan EMI Calculator',
    tagline: 'Monthly installment, total interest and full amortization schedule',
    features: ['Monthly EMI, total interest and total payment', 'Month-by-month amortization schedule with CSV export', 'Tenure in months or years', 'Handles 0% interest loans']
  };

  /** Monthly EMI for principal P, annual rate (%) and n months. */
  function emi(principal, annualRatePct, months) {
    return L.pmt(annualRatePct / 1200, months, principal);
  }

  /** Full schedule; the last row absorbs rounding so the balance ends at 0. */
  function schedule(principal, annualRatePct, months) {
    const r = annualRatePct / 1200;
    const pay = emi(principal, annualRatePct, months);
    const rows = [];
    let bal = principal;
    for (let m = 1; m <= months; m++) {
      const interest = bal * r;
      let princ = pay - interest;
      if (m === months) princ = bal;
      bal = Math.max(0, bal - princ);
      rows.push({ month: m, payment: princ + interest, principal: princ, interest, balance: bal });
    }
    return rows;
  }

  const spec = {
    inputs: [
      { id: 'amount', label: 'Loan amount', type: 'number', value: '1,000,000' },
      { id: 'rate', label: 'Annual interest rate (%)', type: 'number', value: '12' },
      { id: 'tenure', label: 'Tenure', type: 'number', value: '5' },
      { id: 'unit', label: 'Tenure unit', type: 'select', value: 'years', options: [{ value: 'years', label: 'Years' }, { value: 'months', label: 'Months' }] }
    ],
    compute(v) {
      const P = L.num(v.amount, 'Loan amount', { positive: true, max: 1e13 });
      const rate = L.num(v.rate, 'Interest rate', { min: 0, max: 100 });
      const t = L.num(v.tenure, 'Tenure', { positive: true });
      const months = Math.round(v.unit === 'months' ? t : t * 12);
      if (months < 1 || months > 600) L.fail('Tenure must be between 1 and 600 months.');
      const rows = schedule(P, rate, months);
      const total = L.sum(rows.map(r => r.payment));
      return {
        items: [
          { label: 'Monthly installment (EMI)', value: L.fmt(emi(P, rate, months)) },
          { label: 'Total interest', value: L.fmt(total - P) },
          { label: 'Total payment', value: L.fmt(total) },
          { label: 'Number of installments', value: String(months) }
        ],
        bars: [{ label: 'Principal', value: P, display: L.fmt(P, 0) }, { label: 'Interest', value: total - P, display: L.fmt(total - P, 0) }],
        table: {
          caption: 'Amortization schedule',
          columns: ['Month', 'Payment', 'Principal', 'Interest', 'Balance'],
          rows: rows.map(r => [r.month, L.fmt(r.payment), L.fmt(r.principal), L.fmt(r.interest), L.fmt(r.balance)])
        }
      };
    }
  };
  return { meta, spec, emi, schedule };
});
