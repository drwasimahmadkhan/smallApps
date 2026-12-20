(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'cash-flow-forecast',
    name: 'Cash Flow Forecast',
    tagline: '12-month cash in and out projection',
    features: ['Money in and out every month, every quarter, once a year or one time', 'Monthly growth for sales or rising costs', 'Closing balance for each of 12 months', 'Warns which month cash first runs out and the lowest point']
  };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const EVERY = { monthly: 1, quarterly: 3, yearly: 12, once: 0 };

  /** Amount of one line in month m (1-12). Growth compounds each month after the first. */
  function lineAmount(line, m) {
    if (m < line.start) return 0;
    const step = EVERY[line.every];
    const due = step === 0 ? m === line.start : (m - line.start) % step === 0;
    return due ? line.amount * Math.pow(1 + line.growth / 100, m - line.start) : 0;
  }

  function forecast(opening, lines) {
    const months = [];
    let bal = opening;
    for (let m = 1; m <= 12; m++) {
      let cin = 0, cout = 0;
      for (const l of lines) {
        const a = lineAmount(l, m);
        if (l.type === 'in') cin += a; else cout += a;
      }
      bal += cin - cout;
      months.push({ m, cin, cout, net: cin - cout, close: bal });
    }
    return months;
  }

  const spec = {
    inputs: [
      { id: 'opening', label: 'Cash at the start', type: 'number', value: '100,000' },
      { id: 'start', label: 'First month of the forecast', type: 'date', value: '2027-01-01', help: 'Any day in the first month.' },
      { id: 'lines', label: 'Money in and out', type: 'rows', rowName: 'line', wide: true,
        columns: [
          { id: 'name', label: 'Item' },
          { id: 'type', label: 'In or out', type: 'select', value: 'out', options: [{ value: 'in', label: 'Cash in' }, { value: 'out', label: 'Cash out' }] },
          { id: 'amount', label: 'Amount', type: 'number' },
          { id: 'every', label: 'How often', type: 'select', value: 'monthly', options: [{ value: 'monthly', label: 'Every month' }, { value: 'quarterly', label: 'Every 3 months' }, { value: 'yearly', label: 'Once a year' }, { value: 'once', label: 'One time only' }] },
          { id: 'from', label: 'Starting in month (1-12)', type: 'number', value: '1' },
          { id: 'growth', label: 'Growth per month (%)', type: 'number', value: '0' }],
        value: [
          { name: 'Sales', type: 'in', amount: '300,000', every: 'monthly', from: '1', growth: '0' },
          { name: 'Rent', type: 'out', amount: '50,000', every: 'monthly', from: '1', growth: '0' },
          { name: 'Salaries', type: 'out', amount: '200,000', every: 'monthly', from: '1', growth: '0' },
          { name: 'Advance tax', type: 'out', amount: '60,000', every: 'quarterly', from: '3', growth: '0' },
          { name: 'New equipment', type: 'out', amount: '150,000', every: 'once', from: '2', growth: '0' }
        ] }
    ],
    compute(v) {
      const opening = L.num(v.opening, 'Cash at the start', { min: -1e12, max: 1e12 });
      const startDate = L.parseDate(v.start, 'first month', { minYear: 1900, maxYear: 2200 });
      const lines = [];
      (v.lines || []).forEach((r, i) => {
        if (blank(r.name) && blank(r.amount)) return;
        const name = String(r.name || '').trim() || `Line ${i + 1}`;
        lines.push({
          name,
          type: L.choice({ in: 'in', out: 'out' }, r.type, `"in or out" for ${name}`),
          amount: L.num(r.amount, `${name} amount`, { min: 0, max: 1e12 }),
          every: L.choice({ monthly: 'monthly', quarterly: 'quarterly', yearly: 'yearly', once: 'once' }, blank(r.every) ? 'monthly' : r.every, `"how often" for ${name}`),
          start: blank(r.from) ? 1 : L.num(r.from, `${name} starting month`, { min: 1, max: 12, integer: true }),
          growth: blank(r.growth) ? 0 : L.num(r.growth, `${name} growth`, { min: -50, max: 50 })
        });
      });
      if (!lines.length) L.fail('Add at least one line of money in or out.');
      const months = forecast(opening, lines);
      const label = i => { const d = L.addMonths(startDate, i); return `${L.MONTHS[d.getUTCMonth()].slice(0, 3)} ${d.getUTCFullYear()}`; };
      const totalIn = L.sum(months.map(x => x.cin)), totalOut = L.sum(months.map(x => x.cout));
      let low = months[0];
      for (const x of months) if (x.close < low.close) low = x;
      const firstNeg = months.find(x => x.close < 0);
      const items = [
        { label: 'Cash at the end of month 12', value: L.fmt(months[11].close) },
        { label: 'Total cash in', value: L.fmt(totalIn) },
        { label: 'Total cash out', value: L.fmt(totalOut) },
        { label: 'Net change over 12 months', value: (totalIn >= totalOut ? '+' : '−') + L.fmt(Math.abs(totalIn - totalOut)) },
        { label: 'Lowest month-end balance', value: `${L.fmt(low.close)} in ${label(low.m - 1)}` },
        { label: 'Cash runs out', value: firstNeg ? `in ${label(firstNeg.m - 1)} (short by ${L.fmt(-firstNeg.close)})` : 'never in these 12 months' }
      ];
      return {
        items,
        table: {
          caption: 'Month by month',
          columns: ['Month', 'Cash in', 'Cash out', 'Net', 'Closing balance'],
          rows: months.map(x => [label(x.m - 1), L.fmt(x.cin), L.fmt(x.cout), L.fmt(x.net), L.fmt(x.close)])
        },
        note: 'Counts cash when it actually arrives or leaves, not when you invoice. Growth compounds every month from the starting month: a monthly line of 100,000 growing 5% is 105,000 the next month and 110,250 the month after.'
      };
    }
  };
  return { meta, spec, forecast, lineAmount };
});
