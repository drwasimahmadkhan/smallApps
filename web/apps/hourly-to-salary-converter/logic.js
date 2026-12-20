(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'hourly-to-salary-converter',
    name: 'Hourly to Salary Converter',
    tagline: 'Convert between hourly, daily, monthly and yearly pay',
    features: ['Start from hourly, daily, weekly, monthly or yearly pay', 'Your own hours a day, days a week and paid weeks a year',
      'A month is a twelfth of the year (4.33 weeks), not 4 weeks', 'Total paid hours a year']
  };

  // L.num also reads 0x/0b forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }

  const PERIODS = [['hour', 'Hourly'], ['day', 'Daily'], ['week', 'Weekly'], ['month', 'Monthly'], ['year', 'Yearly']];

  /** Pay in every period, from `amount` per `from`. */
  function convert(amount, from, hoursPerDay, daysPerWeek, weeksPerYear) {
    const hoursPerYear = hoursPerDay * daysPerWeek * weeksPerYear;
    const per = { hour: 1, day: hoursPerDay, week: hoursPerDay * daysPerWeek, month: hoursPerYear / 12, year: hoursPerYear };
    if (!per[from]) L.fail('Choose what the pay is per.');
    const hourly = amount / per[from];
    const out = {};
    for (const [k] of PERIODS) out[k] = hourly * per[k];
    out.hoursPerYear = hoursPerYear;
    return out;
  }

  const spec = {
    inputs: [
      { id: 'amount', label: 'Pay', type: 'number', value: '1,000' },
      { id: 'from', label: 'Pay is per', type: 'select', value: 'hour', options: [{ value: 'hour', label: 'Hour' }, { value: 'day', label: 'Day' }, { value: 'week', label: 'Week' }, { value: 'month', label: 'Month' }, { value: 'year', label: 'Year' }] },
      { id: 'hours', label: 'Hours a day', type: 'number', value: '8' },
      { id: 'days', label: 'Days a week', type: 'number', value: '6' },
      { id: 'weeks', label: 'Paid weeks a year', type: 'number', value: '52', help: '52 if paid leave is included; fewer for unpaid time off.' }
    ],
    compute(v) {
      const amount = num(v.amount, 'Pay', { min: 0, max: 1e12 });
      const h = num(v.hours, 'Hours a day', { positive: true, max: 24 });
      const d = num(v.days, 'Days a week', { positive: true, max: 7 });
      const w = num(v.weeks, 'Paid weeks a year', { positive: true, max: 52.18 });
      const r = convert(amount, v.from, h, d, w);
      const items = PERIODS.map(([k, l]) => ({ label: l, value: L.fmt(r[k]), highlight: k !== v.from && k === (v.from === 'hour' ? 'month' : 'hour') }));
      items.push({ label: 'Paid hours a year', value: L.fmtSmart(r.hoursPerYear, 2) });
      items.push({ label: 'Paid hours a month (average)', value: L.fmtSmart(r.hoursPerYear / 12, 2) });
      return {
        items, highlightFirst: false,
        table: { caption: 'Pay in every period', columns: ['Period', 'Pay', 'Hours in period'], rows: PERIODS.map(([k, l]) => [l, L.fmt(r[k]),
          L.fmtSmart({ hour: 1, day: h, week: h * d, month: r.hoursPerYear / 12, year: r.hoursPerYear }[k], 2)]) },
        note: 'Before tax. A month here is one twelfth of the year (about 4.33 weeks), so monthly pay is not simply weekly pay × 4.'
      };
    }
  };
  return { meta, spec, convert };
});
