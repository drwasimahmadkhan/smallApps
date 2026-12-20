(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'freelancer-rate-calculator',
    name: 'Freelancer Rate Calculator',
    tagline: 'Hourly rate needed to hit an annual income target',
    features: ['Counts business costs, income tax and platform fees', 'Only billable hours count: leave out holidays and admin time',
      'Hourly, daily and monthly figures', 'Optional rate in a foreign currency (for example USD on Upwork or Fiverr)']
  };

  /**
   * Revenue needed so that, after platform fees, business costs and income
   * tax on (revenue after fees - costs), you keep the target:
   *   ((R x (1 - fee) - costs) x (1 - tax)) = target
   * A safety buffer is then added on top.
   */
  function rate(p) {
    const afterFees = p.target / (1 - p.tax / 100) + p.costs;
    const revenue = afterFees / (1 - p.fee / 100) * (1 + p.buffer / 100);
    const hours = p.weeks * p.hoursPerWeek;
    return { revenue, hours, hourly: revenue / hours, fees: revenue * p.fee / 100,
      tax: (revenue * (1 - p.fee / 100) - p.costs) * p.tax / 100 };
  }

  const spec = {
    inputs: [
      { id: 'target', label: 'Take-home income you want per year (Rs)', type: 'number', value: '2,400,000' },
      { id: 'costs', label: 'Business costs per year (Rs: internet, software, laptop, workspace)', type: 'number', value: '180,000' },
      { id: 'tax', label: 'Income tax on profit (%)', type: 'number', value: '1', help: 'Example figure. Use your own effective rate; it depends on where you live and how your income is taxed.' },
      { id: 'fee', label: 'Platform or payment fee (% of what clients pay)', type: 'number', value: '10', help: 'For example 10% on many freelance marketplaces; 0 for direct clients.' },
      { id: 'weeks', label: 'Working weeks per year', type: 'number', value: '46', help: '52 minus holidays, Eid, sick days and quiet weeks.' },
      { id: 'hoursPerWeek', label: 'Billable hours per week', type: 'number', value: '25', help: 'Hours clients pay for, not time spent on admin, sales or learning.' },
      { id: 'hoursPerDay', label: 'Hours in a working day', type: 'number', value: '8' },
      { id: 'buffer', label: 'Safety margin (%)', type: 'number', value: '10', help: 'For unpaid invoices and slow months.' },
      { id: 'fx', label: 'Rupees per unit of foreign currency (optional, e.g. per USD)', type: 'number', value: '', help: 'Leave blank to show rupees only. Use today\'s rate.' }
    ],
    compute(v) {
      const p = {
        target: L.num(v.target, 'Take-home income', { positive: true, max: 1e12 }),
        costs: L.num(v.costs === '' ? '0' : v.costs, 'Business costs', { min: 0, max: 1e12 }),
        tax: L.num(v.tax === '' ? '0' : v.tax, 'Income tax', { min: 0, max: 90 }),
        fee: L.num(v.fee === '' ? '0' : v.fee, 'Platform fee', { min: 0, max: 90 }),
        weeks: L.num(v.weeks, 'Working weeks', { positive: true, max: 52 }),
        hoursPerWeek: L.num(v.hoursPerWeek, 'Billable hours per week', { positive: true, max: 100 }),
        buffer: L.num(v.buffer === '' ? '0' : v.buffer, 'Safety margin', { min: 0, max: 200 })
      };
      const day = L.num(v.hoursPerDay, 'Hours in a working day', { positive: true, max: 24 });
      const fxRaw = String(v.fx === undefined || v.fx === null ? '' : v.fx).trim();
      const fx = fxRaw === '' ? 0 : L.num(fxRaw, 'Exchange rate', { positive: true, max: 1e6 });
      const r = rate(p);
      const items = [
        { label: 'Hourly rate to charge', value: 'Rs ' + L.fmt(Math.ceil(r.hourly - 1e-9), 0) + (fx ? ` (about ${L.fmt(r.hourly / fx, 2)} in foreign currency)` : ''), highlight: true },
        { label: `Day rate (${L.fmtSmart(day, 2)} hours)`, value: 'Rs ' + L.fmt(Math.ceil(r.hourly * day - 1e-9), 0) + (fx ? ` (${L.fmt(r.hourly * day / fx, 2)})` : '') },
        { label: 'Clients must pay per year', value: 'Rs ' + L.fmt(r.revenue, 0) },
        { label: 'Average per month', value: 'Rs ' + L.fmt(r.revenue / 12, 0) },
        { label: 'Billable hours per year', value: L.fmt(r.hours, 0) },
        { label: 'Platform fees per year', value: 'Rs ' + L.fmt(r.fees, 0) },
        { label: 'Income tax per year', value: 'Rs ' + L.fmt(r.tax, 0) }
      ];
      return {
        items,
        bars: [{ label: 'Take-home', value: p.target, display: L.fmt(p.target, 0) }, { label: 'Costs', value: p.costs, display: L.fmt(p.costs, 0) },
          { label: 'Tax', value: r.tax, display: L.fmt(r.tax, 0) }, { label: 'Fees', value: r.fees, display: L.fmt(r.fees, 0) },
          { label: 'Safety margin', value: r.revenue - p.target - p.costs - r.tax - r.fees, display: L.fmt(r.revenue - p.target - p.costs - r.tax - r.fees, 0) }],
        note: 'Rates are rounded up to the next rupee. Tax is charged on what you earn after fees and costs; the safety margin is extra on top (it would also be taxed if you earn it). Check market rates for your skill too: this is the floor you need, not what clients will pay.'
      };
    }
  };
  return { meta, spec, rate };
});
