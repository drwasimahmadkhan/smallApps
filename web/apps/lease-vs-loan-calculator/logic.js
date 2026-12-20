(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'lease-vs-loan-calculator', name: 'Lease vs Loan Calculator', tagline: 'Compare leasing and financing a car or equipment',
    features: ['Net cost of leasing vs buying on a loan over the same period', 'Loan installment, interest paid and balance still owed at the end', 'Counts what the asset is worth when the period ends', 'Running costs the lease covers but owning does not', 'Optional discount rate so money paid later counts for less']
  };

  const NUM_RE = /^[-+]?(\d[\d,]*\.?\d*|\.\d+)$/;
  function dec(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s !== '' && !NUM_RE.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, opts);
  }
  function opt0(value, label, opts) { return dec(String(value === undefined ? '' : value).trim() === '' ? '0' : value, label, opts); }

  /**
   * Compare over `months` months. Money is discounted monthly at discountPct/12.
   * Lease: upfront now, monthly payments at the end of each month, end fee at the end.
   * Loan: down payment now, installments while the loan runs (up to `months`),
   * running costs each month, then at the end you are left with the asset
   * (worth `resale`) and any loan balance still owed.
   */
  function compare(o) {
    const d = o.discountPct / 1200;
    const pv = (amt, t) => amt / Math.pow(1 + d, t);
    const annuity = (amt, n) => { let s = 0; for (let t = 1; t <= n; t++) s += pv(amt, t); return s; };
    const T = o.months;
    const lease = { upfront: o.leaseUpfront, payments: o.leaseMonthly * T, endFee: o.leaseEnd };
    lease.total = lease.upfront + lease.payments + lease.endFee;
    lease.pv = o.leaseUpfront + annuity(o.leaseMonthly, T) + pv(o.leaseEnd, T);

    const principal = o.price - o.down;
    const r = o.loanRatePct / 1200;
    const n = o.loanMonths;
    const emi = principal > 0 ? L.pmt(r, n, principal) : 0;
    const paid = Math.min(T, n);
    let bal = principal, interest = 0;
    for (let t = 1; t <= paid; t++) { const i = bal * r; interest += i; bal = bal + i - emi; }
    if (paid === n) bal = 0;
    bal = Math.max(0, bal);
    const loan = { down: o.down, emi, payments: emi * paid, interest, running: o.ownMonthly * T, balance: bal, resale: o.resale };
    loan.total = loan.down + loan.payments + loan.running + loan.balance - loan.resale;
    loan.pv = o.down + annuity(emi, paid) + annuity(o.ownMonthly, T) + pv(bal - o.resale, T);
    return { lease, loan };
  }

  const spec = {
    inputs: [
      { id: 'price', label: 'Price of the car or equipment', type: 'number', value: '1,000,000' },
      { id: 'months', label: 'Compare over (months, usually the lease term)', type: 'number', value: '36' },
      { id: 'leaseMonthly', label: 'Lease: monthly payment', type: 'number', value: '25,000' },
      { id: 'leaseUpfront', label: 'Lease: paid at the start (non-refundable)', type: 'number', value: '50,000' },
      { id: 'leaseEnd', label: 'Lease: fees at the end (return, extra mileage)', type: 'number', value: '0' },
      { id: 'down', label: 'Loan: down payment', type: 'number', value: '200,000' },
      { id: 'rate', label: 'Loan: interest rate (% a year)', type: 'number', value: '12' },
      { id: 'loanMonths', label: 'Loan: term (months)', type: 'number', value: '36' },
      { id: 'resale', label: 'Loan: what it will be worth at the end', type: 'number', value: '600,000', help: 'Your estimate of its resale value when the comparison period ends.' },
      { id: 'ownMonthly', label: 'Loan: monthly costs the lease would have covered', type: 'number', value: '0', help: 'For example insurance or maintenance if the lease includes them. 0 if both are the same.' },
      { id: 'discount', label: 'Discount rate (% a year, 0 to ignore)', type: 'number', value: '0', help: 'What your money could earn elsewhere, such as a savings rate.' }
    ],
    compute(v) {
      const price = dec(v.price, 'Price', { positive: true, max: 1e12 });
      const months = dec(v.months, 'Comparison period', { min: 1, max: 360, integer: true });
      const o = {
        price, months,
        leaseMonthly: dec(v.leaseMonthly, 'Lease monthly payment', { min: 0, max: 1e11 }),
        leaseUpfront: opt0(v.leaseUpfront, 'Lease upfront payment', { min: 0, max: 1e12 }),
        leaseEnd: opt0(v.leaseEnd, 'Lease end fees', { min: 0, max: 1e12 }),
        down: opt0(v.down, 'Down payment', { min: 0, max: 1e12 }),
        loanRatePct: dec(v.rate, 'Loan interest rate', { min: 0, max: 100 }),
        loanMonths: dec(v.loanMonths, 'Loan term', { min: 1, max: 360, integer: true }),
        resale: opt0(v.resale, 'Resale value', { min: 0, max: 1e12 }),
        ownMonthly: opt0(v.ownMonthly, 'Monthly owning costs', { min: 0, max: 1e11 }),
        discountPct: opt0(v.discount, 'Discount rate', { min: 0, max: 100 })
      };
      if (o.down > price) L.fail('The down payment cannot be more than the price.');
      const { lease, loan } = compare(o);
      const useP = o.discountPct > 0;
      const lc = useP ? lease.pv : lease.total, bc = useP ? loan.pv : loan.total;
      const diff = Math.abs(lc - bc);
      const verdict = diff < 0.005 ? 'Both cost the same' : lc < bc ? `Leasing is cheaper by ${L.fmt(diff)}` : `Buying on a loan is cheaper by ${L.fmt(diff)}`;
      const word = useP ? ' (today\'s money)' : '';
      return {
        items: [
          { label: `Verdict over ${months} months`, value: verdict },
          { label: `Cost of leasing${word}`, value: L.fmt(lc) },
          { label: `Net cost of buying on a loan${word}`, value: L.fmt(bc) },
          { label: 'Loan installment', value: `${L.fmt(loan.emi)} a month for ${o.loanMonths} months` },
          { label: `Loan interest paid in ${Math.min(months, o.loanMonths)} months`, value: L.fmt(loan.interest) },
          { label: 'Loan balance still owed at the end', value: L.fmt(loan.balance) }
        ],
        bars: [{ label: 'Lease', value: lc, display: L.fmt(lc, 0) }, { label: 'Loan', value: bc, display: L.fmt(bc, 0) }],
        table: {
          caption: `Money in and out over ${months} months (not discounted)`,
          columns: ['Item', 'Lease', 'Loan'],
          rows: [
            ['Paid at the start', L.fmt(lease.upfront), L.fmt(loan.down)],
            ['Monthly payments', L.fmt(lease.payments), L.fmt(loan.payments)],
            ['Running costs the lease covers', '0.00', L.fmt(loan.running)],
            ['Fees or loan balance at the end', L.fmt(lease.endFee), L.fmt(loan.balance)],
            ['Less: value of what you own at the end', '0.00', '-' + L.fmt(loan.resale)],
            ['Net cost', L.fmt(lease.total), L.fmt(loan.total)]
          ]
        },
        note: 'Net cost of buying = everything you pay minus what the asset is worth at the end. The resale value is your estimate; a lower one makes the loan look worse. Taxes, registration and Islamic ijarah terms differ by provider and are not included unless you add them.'
      };
    }
  };
  return { meta, spec, compare };
});
