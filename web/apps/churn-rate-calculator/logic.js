(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'churn-rate-calculator',
    name: 'Churn Rate Calculator',
    tagline: 'Monthly churn and retention',
    features: ['Churn and retention from start, new and end customer counts', 'Converts a quarter or year into an equal monthly rate', 'Yearly churn and average customer lifetime', '12-month projection of your customer count']
  };

  /**
   * start: customers at the start, added: new customers during the period,
   * end: customers at the end, months: length of the period.
   */
  function churn(start, added, end, months) {
    const lost = start + added - end;
    const rate = lost / start;
    const retention = (end - added) / start;
    const monthly = 1 - Math.pow(1 - Math.min(rate, 1), 1 / months);
    return { lost, rate, retention, monthly, yearly: 1 - Math.pow(1 - monthly, 12), lifetime: monthly > 0 ? 1 / monthly : Infinity };
  }

  const spec = {
    inputs: [
      { id: 'start', label: 'Customers at the start', type: 'number', value: '1,000' },
      { id: 'added', label: 'New customers during the period', type: 'number', value: '150' },
      { id: 'end', label: 'Customers at the end', type: 'number', value: '1,050' },
      { id: 'months', label: 'Length of the period', type: 'select', value: '1', options: [{ value: '1', label: '1 month' }, { value: '3', label: '3 months (quarter)' }, { value: '6', label: '6 months' }, { value: '12', label: '12 months (year)' }] }
    ],
    compute(v) {
      const start = L.num(v.start, 'Customers at the start', { min: 1, max: 1e10, integer: true });
      const added = L.num(v.added, 'New customers', { min: 0, max: 1e10, integer: true });
      const end = L.num(v.end, 'Customers at the end', { min: 0, max: 1e10, integer: true });
      const months = L.choice({ 1: 1, 3: 3, 6: 6, 12: 12 }, String(v.months), 'period length');
      if (end > start + added) L.fail(`Customers at the end (${L.fmt(end, 0)}) cannot be more than start + new (${L.fmt(start + added, 0)}).`);
      const r = churn(start, added, end, months);
      if (r.lost > start) L.fail(`You lost ${L.fmt(r.lost, 0)} customers but started with only ${L.fmt(start, 0)}, so some of the new customers left too. Churn over this period would be above 100%; work it out for a shorter period (for example 1 month), or check the new and end numbers.`);
      const items = [
        { label: months === 1 ? 'Monthly churn' : `Churn over ${months} months`, value: L.pct(r.rate * 100) },
        { label: months === 1 ? 'Monthly retention' : `Retention over ${months} months`, value: L.pct(r.retention * 100) },
        { label: 'Customers lost', value: L.fmt(r.lost, 0) },
        { label: 'Net growth', value: (end >= start ? '+' : '−') + L.fmt(Math.abs(end - start), 0) + ` (${end >= start ? '+' : '−'}${L.pct(Math.abs(end - start) / start * 100)})` }
      ];
      if (months > 1) items.push({ label: 'Equal monthly churn', value: L.pct(r.monthly * 100) });
      items.push({ label: 'Yearly churn at this rate', value: L.pct(r.yearly * 100) });
      items.push({ label: 'Average customer lifetime', value: isFinite(r.lifetime) ? `${L.fmt(r.lifetime, 1)} months` : 'no churn: no limit' });
      const newPerMonth = added / months;
      const rows = [];
      let n = end;
      for (let m = 1; m <= 12; m++) {
        n = n * (1 - r.monthly) + newPerMonth;
        rows.push([`Month ${m}`, L.fmt(n, 0)]);
      }
      const steady = r.monthly > 0 ? newPerMonth / r.monthly : null;
      return {
        items,
        table: { caption: `Next 12 months if churn and new customers (${L.fmt(newPerMonth, 1)} a month) stay the same`, columns: ['Month', 'Customers'], rows },
        note: 'Churn = customers lost ÷ customers at the start. Retention = (end − new) ÷ start, so new customers do not hide losses.'
          + (steady !== null ? ` At this rate the customer count levels off near ${L.fmt(steady, 0)}.` : '')
      };
    }
  };
  return { meta, spec, churn };
});
