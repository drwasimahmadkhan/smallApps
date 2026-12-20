(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'invoice-late-fee-calculator', name: 'Invoice Late Fee Calculator', tagline: 'Late fee and interest on overdue invoices',
    features: ['Days overdue from the due date to the payment date', 'Grace period before any charge applies', 'Flat late fee as an amount or a percent of the invoice', 'Simple interest per year or per month, accrued daily', 'What the bill grows to if paid 15 to 365 days late']
  };

  function dec(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s !== '' && !/^[-+]?(\d[\d,]*\.?\d*|\.\d+)$/.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, opts);
  }

  /**
   * Charges for an invoice paid `daysLate` days after its due date.
   * o: { amount, grace, flat, flatType: 'amount'|'pct', annualRatePct, fromGrace }
   * Nothing is charged while daysLate <= grace. Interest is simple interest
   * accrued per day on a 365-day year, counted from the due date, or from the
   * end of the grace period when fromGrace is set.
   */
  function charges(daysLate, o) {
    if (daysLate <= o.grace) return { late: daysLate > 0, charged: false, interestDays: 0, fee: 0, interest: 0, total: o.amount };
    const interestDays = o.fromGrace ? daysLate - o.grace : daysLate;
    const fee = o.flatType === 'pct' ? o.amount * o.flat / 100 : o.flat;
    const interest = o.amount * o.annualRatePct / 100 * interestDays / 365;
    return { late: true, charged: true, interestDays, fee, interest, total: o.amount + fee + interest };
  }

  const spec = {
    inputs: [
      { id: 'amount', label: 'Invoice amount', type: 'number', value: '100,000' },
      { id: 'due', label: 'Due date', type: 'date', value: '2026-01-01' },
      { id: 'paid', label: 'Paid on (or today)', type: 'date', value: '2026-03-02' },
      { id: 'grace', label: 'Grace period (days)', type: 'number', value: '0' },
      { id: 'flat', label: 'Flat late fee', type: 'number', value: '2,000' },
      { id: 'flatType', label: 'Flat fee is', type: 'select', value: 'amount', options: [{ value: 'amount', label: 'A fixed amount' }, { value: 'pct', label: '% of the invoice' }] },
      { id: 'rate', label: 'Interest rate (%)', type: 'number', value: '18', help: 'Use the rate in your contract or terms of sale. 0 for no interest.' },
      { id: 'ratePer', label: 'Rate is', type: 'select', value: 'year', options: [{ value: 'year', label: 'Per year' }, { value: 'month', label: 'Per month' }] },
      { id: 'fromGrace', label: 'Charge interest only after the grace period', type: 'checkbox', value: false }
    ],
    compute(v) {
      const amount = dec(v.amount, 'Invoice amount', { positive: true, max: 1e13 });
      const due = L.parseDate(v.due, 'Due date');
      const paid = L.parseDate(v.paid, 'Paid on date');
      const grace = dec(v.grace === '' ? '0' : v.grace, 'Grace period', { min: 0, max: 3650, integer: true });
      if (!['amount', 'pct'].includes(v.flatType)) L.fail('Choose whether the flat fee is an amount or a percent.');
      const flat = dec(v.flat === '' ? '0' : v.flat, 'Flat late fee', { min: 0, max: v.flatType === 'pct' ? 100 : 1e13 });
      if (!['year', 'month'].includes(v.ratePer)) L.fail('Choose whether the rate is per year or per month.');
      const rate = dec(v.rate === '' ? '0' : v.rate, 'Interest rate', { min: 0, max: v.ratePer === 'month' ? 50 : 600 });
      const annual = v.ratePer === 'month' ? rate * 12 : rate;
      const days = L.daysBetween(due, paid);
      if (days > 36500) L.fail('The payment date is more than 100 years after the due date.');
      const o = { amount, grace, flat, flatType: v.flatType, annualRatePct: annual, fromGrace: !!v.fromGrace };
      const c = charges(days, o);
      const status = days <= 0 ? (days === 0 ? 'Paid on the due date' : `Paid ${-days} day${days === -1 ? '' : 's'} early`)
        : !c.charged ? `${days} day${days === 1 ? '' : 's'} late, within the ${grace}-day grace period` : `${days} day${days === 1 ? '' : 's'} late`;
      const proj = [15, 30, 60, 90, 180, 365].map(d => {
        const p = charges(d, o);
        return [String(d), L.formatDate(L.addDays(due, d)), L.fmt(p.fee), L.fmt(p.interest), L.fmt(p.total)];
      });
      return {
        items: [
          { label: 'Total now due', value: L.fmt(c.total) },
          { label: 'Status', value: status },
          { label: 'Flat late fee', value: L.fmt(c.fee) },
          { label: `Interest (${c.interestDays} day${c.interestDays === 1 ? '' : 's'} at ${L.fmtSmart(annual, 4)}% a year)`, value: L.fmt(c.interest) },
          { label: 'Late charges in total', value: L.fmt(c.fee + c.interest) },
          { label: 'Interest per extra day', value: L.fmt(amount * annual / 100 / 365) }
        ],
        table: { caption: 'If the invoice is paid this many days late', columns: ['Days late', 'Paid on', 'Flat fee', 'Interest', 'Total'], rows: proj },
        note: 'Simple interest on the invoice amount, accrued daily on a 365-day year (a monthly rate is treated as 12 times a year). Check that your contract allows late charges and any legal limit on them.'
      };
    }
  };
  return { meta, spec, charges };
});
