(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'loan-emi-calculator',
    name: 'Loan EMI Calculator',
    tagline: 'Monthly installment, total interest and full amortization schedule',
    features: ['Monthly EMI, total interest and total payment', 'Month-by-month amortization schedule with CSV export', 'Tenure in months or years', 'Handles 0% interest loans',
      'Reducing-balance rate (banks) or flat rate (some car and appliance quotes)', 'Schedule rounded to the paisa like a bank statement: the rows add up exactly to the totals']
  };

  /** Monthly EMI for principal P, annual rate (%) and n months. */
  function emi(principal, annualRatePct, months) {
    return L.pmt(annualRatePct / 1200, months, principal);
  }

  /**
   * Full schedule worked in whole paisa (cents) like a bank statement: the installment is the EMI rounded
   * to 2 decimals, each month's interest is rounded, and the last row absorbs what is left so the balance
   * ends at exactly 0 and the rows add up to the totals.
   * Flat rate: interest is charged on the original amount for the whole term and spread evenly.
   */
  function schedule(principal, annualRatePct, months, flat) {
    const rows = [];
    let bal = Math.round(principal * 100);
    if (flat) {
      const intTotal = Math.round(bal * annualRatePct / 100 * months / 12);
      const intEach = Math.round(intTotal / months), prEach = Math.round(bal / months);
      for (let m = 1; m <= months; m++) {
        const last = m === months;
        const i = last ? intTotal - intEach * (months - 1) : intEach;
        const p = last ? bal : prEach;
        bal -= p;
        rows.push({ month: m, payment: (p + i) / 100, principal: p / 100, interest: i / 100, balance: bal / 100 });
      }
      return rows;
    }
    const r = annualRatePct / 1200;
    const pay = Math.round(emi(principal, annualRatePct, months) * 100);
    for (let m = 1; m <= months; m++) {
      const i = Math.round(bal * r);
      let p = pay - i;
      if (m === months || p > bal) p = bal;
      bal -= p;
      rows.push({ month: m, payment: (p + i) / 100, principal: p / 100, interest: i / 100, balance: bal / 100 });
      if (bal === 0) break;
    }
    return rows;
  }

  const spec = {
    inputs: [
      { id: 'amount', label: 'Loan amount', type: 'number', value: '1,000,000' },
      { id: 'rate', label: 'Annual interest rate (%)', type: 'number', value: '12' },
      { id: 'tenure', label: 'Tenure', type: 'number', value: '5' },
      { id: 'unit', label: 'Tenure unit', type: 'select', value: 'years', options: [{ value: 'years', label: 'Years' }, { value: 'months', label: 'Months' }] },
      { id: 'rateType', label: 'Rate type', type: 'select', value: 'reducing', options: [{ value: 'reducing', label: 'Reducing balance (bank loans, most mortgages)' }, { value: 'flat', label: 'Flat rate (on the full amount for the whole term)' }] }
    ],
    compute(v) {
      const P = L.num(v.amount, 'Loan amount', { positive: true, max: 1e11 });
      const rate = L.num(v.rate, 'Interest rate', { min: 0, max: 100 });
      const t = L.num(v.tenure, 'Tenure', { positive: true, max: 1e4 });
      const unit = v.unit === undefined || v.unit === '' ? 'years' : v.unit;
      L.choice({ years: 1, months: 1 }, unit, 'tenure unit');
      const flat = (v.rateType === undefined || v.rateType === '' ? 'reducing' : v.rateType) === 'flat';
      if (!flat) L.choice({ reducing: 1 }, v.rateType === undefined || v.rateType === '' ? 'reducing' : v.rateType, 'rate type');
      const exact = unit === 'months' ? t : t * 12;
      const months = Math.round(exact);
      if (months < 1 || months > 600) L.fail('Tenure must be between 1 and 600 months.');
      if (Math.abs(exact - months) > 1e-6) L.fail(unit === 'months' ? 'Tenure in months must be a whole number.' : `${L.fmtSmart(t, 4)} years is ${L.fmtSmart(exact, 2)} months: use a tenure that comes to whole months, such as 2.5 years.`);
      const rows = schedule(P, rate, months, flat);
      const cents = rows.reduce((a, r) => a + Math.round(r.payment * 100), 0);
      const total = cents / 100;
      const interest = (cents - Math.round(P * 100)) / 100;
      const first = rows[0].payment, last = rows[rows.length - 1].payment;
      return {
        items: [
          { label: 'Monthly installment (EMI)', value: L.fmt(first) },
          { label: 'Total interest', value: L.fmt(interest) },
          { label: 'Total payment', value: L.fmt(total) },
          { label: 'Number of installments', value: String(months) + (Math.abs(last - first) >= 0.005 ? ` (the last one is ${L.fmt(last)} to settle rounding)` : '') }
        ],
        note: flat ? 'Flat rate: interest is charged on the full amount for the whole term even as you repay it, so it costs more than the same reducing-balance rate. Ask the lender for the reducing-balance (APR) rate to compare offers.'
          : 'Reducing balance: each month\'s interest is charged only on what you still owe. Installments are rounded to 2 decimals and the last one settles the rounding.',
        bars: [{ label: 'Principal', value: P, display: L.fmt(P, 0) }, { label: 'Interest', value: interest, display: L.fmt(interest, 0) }],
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
