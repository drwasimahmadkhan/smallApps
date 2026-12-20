(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'customer-lifetime-value',
    name: 'Customer Lifetime Value',
    tagline: 'CLV from revenue, margin and churn',
    features: ['Lifetime value = margin per period ÷ churn', 'Average customer lifetime', 'LTV to acquisition cost ratio and payback time', 'Value earned after 1, 2, 3 and 5 years']
  };

  const blank = x => x === undefined || x === null || String(x).trim() === '';

  /**
   * Simple CLV: a customer gives `profit` per period and leaves with
   * probability `churn` each period, so the expected lifetime is 1/churn
   * periods and the expected total profit is profit/churn.
   */
  function clv(revenue, marginPct, churnPct) {
    const profit = revenue * marginPct / 100, c = churnPct / 100;
    return { profit, lifetime: 1 / c, value: profit / c };
  }

  /** Expected profit earned in the first n periods: profit × (1 − (1 − c)^n) / c. */
  function earnedBy(profit, churnPct, n) {
    const c = churnPct / 100;
    return profit * (1 - Math.pow(1 - c, n)) / c;
  }

  const PERIODS = { month: { one: 'month', perYear: 12 }, year: { one: 'year', perYear: 1 } };

  const spec = {
    inputs: [
      { id: 'revenue', label: 'Average revenue per customer per period', type: 'number', value: '2,000' },
      { id: 'period', label: 'Period', type: 'select', value: 'month', options: [{ value: 'month', label: 'Month' }, { value: 'year', label: 'Year' }] },
      { id: 'margin', label: 'Gross margin (%)', type: 'number', value: '60', help: 'Share of revenue left after the direct cost of serving the customer.' },
      { id: 'churn', label: 'Churn per period (%)', type: 'number', value: '5', help: 'Share of customers who leave each period.' },
      { id: 'cac', label: 'Cost to acquire a customer (optional)', type: 'number', value: '6,000' }
    ],
    compute(v) {
      const revenue = L.num(v.revenue, 'Average revenue', { min: 0, max: 1e11 });
      const per = L.choice(PERIODS, v.period, 'period');
      const margin = L.num(v.margin, 'Gross margin', { min: 0, max: 100 });
      const churn = L.num(v.churn, 'Churn', { min: 0, max: 100 });
      if (churn === 0) L.fail('Churn must be greater than 0. With no churn a customer never leaves, so lifetime value has no limit.');
      if (churn < 0.01) L.fail('Churn must be at least 0.01%.');
      const cac = blank(v.cac) ? 0 : L.num(v.cac, 'Acquisition cost', { min: 0, max: 1e12 });
      const r = clv(revenue, margin, churn);
      const items = [
        { label: 'Customer lifetime value (profit)', value: L.fmt(r.value) },
        { label: `Profit per customer per ${per.one}`, value: L.fmt(r.profit) },
        { label: 'Average customer lifetime', value: `${L.fmt(r.lifetime, 1)} ${per.one}s` + (per.perYear === 12 ? ` (${L.fmt(r.lifetime / 12, 1)} years)` : '') },
        { label: 'Lifetime revenue', value: L.fmt(revenue * r.lifetime) }
      ];
      if (cac > 0) {
        items.push({ label: 'LTV : CAC ratio', value: `${L.fmt(r.value / cac, 2)} : 1` });
        items.push({ label: 'Profit left after acquisition cost', value: L.fmt(r.value - cac) });
        items.push({ label: 'Payback time for acquisition cost', value: r.profit > 0 ? `${L.fmt(cac / r.profit, 1)} ${per.one}s of profit` : 'never (no profit per period)' });
      }
      const rows = [1, 2, 3, 5].map(y => {
        const n = y * per.perYear;
        const still = Math.pow(1 - churn / 100, n);
        return [`After ${y} year${y > 1 ? 's' : ''}`, L.pct(still * 100, 1), L.fmt(earnedBy(r.profit, churn, n)), r.value > 0 ? L.pct(earnedBy(r.profit, churn, n) / r.value * 100, 1) : '—'];
      });
      rows.push(['Whole lifetime', '0.0%', L.fmt(r.value), r.value > 0 ? '100.0%' : '—']);
      return {
        items,
        table: { caption: 'Expected profit earned over time from one new customer', columns: ['When', 'Customers still with you', 'Profit earned so far', 'Share of lifetime value'], rows },
        note: 'Simple model: revenue, margin and churn stay the same and future money is not discounted. A ratio of about 3 : 1 or better is a common target for LTV : CAC.'
      };
    }
  };
  return { meta, spec, clv, earnedBy };
});
