(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'mortgage-affordability-calculator',
    name: 'Mortgage Affordability Calculator',
    tagline: 'Maximum home price you can afford from income and debts',
    features: ['Housing and total debt-to-income limits (like the 28/36 rule or a bank\'s DBR)', 'Counts existing loan payments and monthly property costs',
      'Respects the bank\'s maximum financing share of the price', 'Shows which limit holds you back']
  };

  /** Present value of n monthly payments of pmt at annual rate (%). */
  function loanFor(payment, annualPct, months) {
    const r = annualPct / 1200;
    if (r === 0) return payment * months;
    return payment * (1 - Math.pow(1 + r, -months)) / r;
  }

  function afford(p) {
    const byHousing = p.income * p.frontPct / 100;
    const byTotal = p.income * p.backPct / 100 - p.debts;
    const maxHousing = Math.min(byHousing, byTotal);
    const maxPayment = Math.max(0, maxHousing - p.costs);
    const months = p.years * 12;
    const loanByIncome = loanFor(maxPayment, p.rate, months);
    const priceByIncome = loanByIncome + p.down;
    const priceByLtv = p.ltv >= 100 ? Infinity : p.down / (1 - p.ltv / 100);
    const price = Math.min(priceByIncome, priceByLtv);
    const loan = Math.max(0, price - p.down);
    const payment = loan === 0 ? 0 : L.pmt(p.rate / 1200, months, loan);
    const limit = maxPayment === 0 ? 'income' : priceByLtv < priceByIncome ? 'downpayment' : byTotal < byHousing ? 'debts' : 'housing';
    return { byHousing, byTotal, maxHousing, maxPayment, loan, price, payment, limit, totalInterest: payment * months - loan };
  }

  const WHY = {
    housing: 'Your housing payment limit (share of income for housing).',
    debts: 'Your total debt limit: existing loan payments use up part of it.',
    downpayment: 'Your down payment: the bank finances only part of the price.',
    income: 'Your income limits leave nothing for a loan payment after debts and property costs.'
  };

  const spec = {
    inputs: [
      { id: 'income', label: 'Gross monthly income of the household (Rs)', type: 'number', value: '400,000' },
      { id: 'debts', label: 'Existing monthly loan payments (car, card, personal) (Rs)', type: 'number', value: '30,000' },
      { id: 'down', label: 'Down payment you have (Rs)', type: 'number', value: '4,000,000' },
      { id: 'rate', label: 'Home loan interest rate (% per year)', type: 'number', value: '14', help: 'Example figure. Use the rate your bank quotes.' },
      { id: 'years', label: 'Loan term (years)', type: 'number', value: '20' },
      { id: 'costs', label: 'Monthly property costs (tax, insurance, maintenance) (Rs)', type: 'number', value: '5,000' },
      { id: 'frontPct', label: 'Max share of income for housing (%)', type: 'number', value: '28', help: '28% is the common rule of thumb.' },
      { id: 'backPct', label: 'Max share of income for all debt payments (%)', type: 'number', value: '40', help: 'Banks call this the debt burden ratio (DBR). 36% is the classic rule; many banks allow 40-50%.' },
      { id: 'ltv', label: 'Bank finances at most (% of price)', type: 'number', value: '75' }
    ],
    compute(v) {
      const income = L.num(v.income, 'Monthly income', { positive: true, max: 1e11 });
      const debts = L.num(v.debts === '' ? '0' : v.debts, 'Existing loan payments', { min: 0, max: 1e11 });
      const down = L.num(v.down === '' ? '0' : v.down, 'Down payment', { min: 0, max: 1e13 });
      const rate = L.num(v.rate, 'Interest rate', { min: 0, max: 60 });
      const years = L.num(v.years, 'Loan term', { integer: true, min: 1, max: 40 });
      const costs = L.num(v.costs === '' ? '0' : v.costs, 'Monthly property costs', { min: 0, max: 1e11 });
      const frontPct = L.num(v.frontPct, 'Housing share of income', { positive: true, max: 100 });
      const backPct = L.num(v.backPct, 'Total debt share of income', { positive: true, max: 100 });
      const ltv = L.num(v.ltv, 'Maximum financing', { min: 0, max: 100 });
      const r = afford({ income, debts, down, rate, years, costs, frontPct, backPct, ltv });
      return {
        items: [
          { label: 'Maximum home price', value: 'Rs ' + L.fmt(r.price, 0), highlight: true },
          { label: 'Loan amount', value: 'Rs ' + L.fmt(r.loan, 0) + (r.price > 0 ? ` (${L.fmt(r.loan / r.price * 100, 1)}% of price)` : '') },
          { label: 'Monthly loan payment', value: 'Rs ' + L.fmt(r.payment, 0) },
          { label: 'Monthly housing cost with property costs', value: 'Rs ' + L.fmt(r.payment + (r.loan > 0 ? costs : 0), 0) },
          { label: 'Housing budget allowed by the housing share', value: 'Rs ' + L.fmt(r.byHousing, 0) },
          { label: 'Housing budget allowed by the total debt share', value: 'Rs ' + L.fmt(Math.max(0, r.byTotal), 0) },
          { label: 'Total interest over the loan', value: 'Rs ' + L.fmt(r.totalInterest, 0) },
          { label: 'What limits you', value: WHY[r.limit] }
        ],
        bars: [{ label: 'Down payment', value: down, display: L.fmt(down, 0) }, { label: 'Loan', value: r.loan, display: L.fmt(r.loan, 0) }],
        note: 'This is a rule-of-thumb estimate, not a bank offer. Banks also look at age, job, credit history and the property itself. Leave room in your budget for registration fees, transfer taxes and moving costs.'
      };
    }
  };
  return { meta, spec, afford, loanFor };
});
