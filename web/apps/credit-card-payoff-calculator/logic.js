(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'credit-card-payoff-calculator', name: 'Credit Card Payoff Calculator', tagline: 'Months and interest to clear a card balance at a set payment',
    features: ['Months to pay off and total interest', 'Payment needed to clear it in a set time', 'Warns when the payment never clears the balance'] };
  function payoff(balance, aprPct, payment) {
    const r = aprPct / 1200;
    if (payment <= balance * r) return null;
    let bal = balance, months = 0, interest = 0;
    const rows = [];
    while (bal > 1e-9 && months < 1200) {
      const i = bal * r; interest += i; months++;
      const pay = Math.min(payment, bal + i);
      bal = bal + i - pay;
      rows.push({ month: months, pay, interest: i, balance: bal });
    }
    if (bal > 1e-9) return { months, interest, rows, tooLong: true };
    return { months, interest, rows };
  }
  function paymentFor(balance, aprPct, months) { return L.pmt(aprPct / 1200, months, balance); }
  const spec = {
    inputs: [
      { id: 'balance', label: 'Card balance', type: 'number', value: '150,000' },
      { id: 'apr', label: 'Interest rate per year (APR %)', type: 'number', value: '36' },
      { id: 'payment', label: 'Monthly payment', type: 'number', value: '10,000' },
      { id: 'target', label: 'Or: clear it in how many months', type: 'number', value: '12' }
    ],
    compute(v) {
      const b = L.num(v.balance, 'Balance', { positive: true, max: 1e13 });
      const apr = L.num(v.apr, 'APR', { min: 0, max: 200 });
      const p = L.num(v.payment, 'Monthly payment', { positive: true });
      const t = L.num(v.target || '12', 'Months', { integer: true, min: 1, max: 600 });
      const res = payoff(b, apr, p);
      const need = paymentFor(b, apr, t);
      if (!res) return { items: [{ label: 'Payoff', value: 'Never at this payment' }, { label: 'Payment to clear in ' + t + ' months', value: L.fmt(need) }], note: 'Your payment is not more than the monthly interest (' + L.fmt(b * apr / 1200) + '), so the balance never goes down.' };
      if (res.tooLong) return { items: [{ label: 'Payoff', value: 'More than 100 years at this payment' }, { label: 'Payment to clear in ' + t + ' months', value: L.fmt(need) }], note: 'Your payment is only just above the monthly interest (' + L.fmt(b * apr / 1200) + '); raise it to make real progress.' };
      return {
        items: [
          { label: 'Months to pay off', value: String(res.months) + ' (' + Math.floor(res.months / 12) + 'y ' + (res.months % 12) + 'm)' },
          { label: 'Total interest', value: L.fmt(res.interest) },
          { label: 'Total paid', value: L.fmt(b + res.interest) },
          { label: 'Payment to clear in ' + t + ' months', value: L.fmt(need) }
        ],
        table: { caption: 'Payoff schedule', columns: ['Month', 'Payment', 'Interest', 'Balance'], rows: res.rows.map(r => [r.month, L.fmt(r.pay), L.fmt(r.interest), L.fmt(r.balance)]) }
      };
    }
  };
  return { meta, spec, payoff, paymentFor };
});
