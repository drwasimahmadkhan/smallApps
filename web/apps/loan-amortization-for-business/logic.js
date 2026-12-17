(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'loan-amortization-for-business',
    name: 'Loan Amortization for Business',
    tagline: 'Schedule for business loans',
    features: ['Monthly, quarterly or half-yearly installments', 'Grace period with interest-only payments', 'Dated schedule from your first payment date', 'Interest per year for your accounts and tax return', 'Upfront processing fee included in the total cost']
  };

  const FREQ = { 1: { name: 'Monthly', per: 12 }, 3: { name: 'Quarterly', per: 4 }, 6: { name: 'Half-yearly', per: 2 } };

  const cents = n => L.round(n, 2);

  /**
   * Reducing-balance schedule, as a bank prints it: the installment and each
   * row's interest are rounded to the paisa, and the last row clears whatever
   * balance is left, so the columns add up exactly. `grace` payments are
   * interest only, then the loan is repaid in equal installments.
   */
  function schedule(principal, annualPct, payments, perYear, grace) {
    const r = annualPct / 100 / perYear;
    const repay = payments - grace;
    const inst = cents(L.pmt(r, repay, principal));
    const rows = [];
    let bal = cents(principal);
    for (let k = 1; k <= payments; k++) {
      const interest = cents(bal * r);
      let princ = k <= grace ? 0 : cents(inst - interest);
      if (k === payments || princ > bal) princ = bal;
      bal = cents(bal - princ);
      rows.push({ k, payment: cents(princ + interest), principal: princ, interest, balance: bal });
    }
    return { installment: inst, graceInterest: cents(principal * r), rows };
  }

  const spec = {
    inputs: [
      { id: 'amount', label: 'Loan amount', type: 'number', value: '5,000,000' },
      { id: 'rate', label: 'Interest rate per year (%)', type: 'number', value: '16', help: 'For a KIBOR-linked loan, use KIBOR + the bank\'s spread, e.g. 11% + 3% = 14%.' },
      { id: 'years', label: 'Loan length (years)', type: 'number', value: '3' },
      { id: 'freq', label: 'Installments', type: 'select', value: '1', options: [{ value: '1', label: 'Monthly' }, { value: '3', label: 'Quarterly' }, { value: '6', label: 'Half-yearly' }] },
      { id: 'grace', label: 'Grace period (installments with interest only)', type: 'number', value: '0' },
      { id: 'first', label: 'First installment date', type: 'date', value: '2027-01-31' },
      { id: 'fee', label: 'Processing fee (% of loan, paid upfront)', type: 'number', value: '1' }
    ],
    compute(v) {
      const P = L.num(v.amount, 'Loan amount', { positive: true, max: 1e12 });
      const rate = L.num(v.rate, 'Interest rate', { min: 0, max: 60 });
      const years = L.num(v.years, 'Loan length', { min: 0.25, max: 30 });
      const step = Number(v.freq);
      const f = L.choice(FREQ, String(v.freq), 'installment frequency');
      const payments = years * f.per;
      if (!Number.isInteger(Math.round(payments * 1e9) / 1e9)) L.fail(`${years} years is not a whole number of ${f.name.toLowerCase()} installments (${f.per} a year). Change the loan length.`);
      const n = Math.round(payments);
      const grace = L.num(v.grace, 'Grace period', { min: 0, integer: true });
      if (grace >= n) L.fail(`The grace period must be shorter than the loan (${n} installments).`);
      const first = L.parseDate(v.first, 'first installment date', { minYear: 1900, maxYear: 2200 });
      const feePct = String(v.fee === undefined ? '' : v.fee).trim() === '' ? 0 : L.num(v.fee, 'Processing fee', { min: 0, max: 20 });
      const s = schedule(P, rate, n, f.per, grace);
      const totalPaid = L.sum(s.rows.map(r => r.payment));
      const interest = totalPaid - P;
      const fee = P * feePct / 100;
      const dates = s.rows.map((r, i) => L.addMonths(first, i * step));
      const byYear = new Map();
      s.rows.forEach((r, i) => {
        const y = dates[i].getUTCFullYear();
        const t = byYear.get(y) || { interest: 0, principal: 0 };
        t.interest += r.interest; t.principal += r.principal; byYear.set(y, t);
      });
      const items = [
        { label: `${f.name} installment`, value: L.fmt(s.installment) },
        { label: 'Total interest', value: L.fmt(interest) },
        { label: 'Processing fee', value: L.fmt(fee) },
        { label: 'Total cost of the loan (interest + fee)', value: L.fmt(interest + fee) },
        { label: 'Total repaid', value: L.fmt(totalPaid) },
        { label: 'Last installment', value: L.formatDate(dates[n - 1]) },
        { label: 'Interest by calendar year', value: [...byYear].map(([y, t]) => `${y}: ${L.fmt(t.interest)}`).join('; ') }
      ];
      if (grace > 0) items.splice(1, 0, { label: `Interest-only installment (first ${grace})`, value: L.fmt(s.graceInterest) });
      return {
        items,
        table: {
          caption: 'Repayment schedule',
          columns: ['#', 'Date', 'Installment', 'Principal', 'Interest', 'Balance'],
          rows: s.rows.map((r, i) => [r.k, L.formatDate(dates[i]), L.fmt(r.payment), L.fmt(r.principal), L.fmt(r.interest), L.fmt(r.balance)])
        },
        bars: [{ label: 'Principal', value: P, display: L.fmt(P, 0) }, { label: 'Interest', value: interest, display: L.fmt(interest, 0) }, { label: 'Fee', value: fee, display: L.fmt(fee, 0) }],
        note: 'Reducing-balance method with a fixed rate; interest for each installment is the yearly rate ÷ installments per year on the balance still owed, rounded to the paisa. The last installment clears the few paisa of rounding left over. A floating (KIBOR) rate will change the installments when it resets. Dates falling on a short month move to its last day.'
      };
    }
  };
  return { meta, spec, schedule };
});
