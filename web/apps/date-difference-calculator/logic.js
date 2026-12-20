(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'date-difference-calculator', name: 'Date Difference Calculator', tagline: 'Days, weeks and months between two dates',
    features: ['Exact years, months and days', 'Total days, weeks, hours', 'Option to count the end date too', 'Weekdays and weekend days'] };
  function diff(aISO, bISO, includeEnd) {
    let a = L.parseDate(aISO, 'Start date'), b = L.parseDate(bISO, 'End date');
    const swapped = b < a;
    if (swapped) [a, b] = [b, a];
    const end = includeEnd ? L.addDays(b, 1) : b;
    const days = L.daysBetween(a, end);
    let weekend = 0;
    const full = Math.floor(days / 7) * 7; weekend = full / 7 * 2;
    for (let i = full; i < days; i++) { const d = L.addDays(a, i).getUTCDay(); if (d === 0 || d === 6) weekend++; }
    return { ymd: L.ymdDiff(a, end), days, weeks: days / 7, weekend, weekdays: days - weekend, swapped };
  }
  const spec = {
    inputs: [
      { id: 'a', label: 'Start date', type: 'date', value: () => L.todayISO() },
      { id: 'b', label: 'End date', type: 'date', value: () => L.formatDate(L.addMonths(L.parseDate(L.todayISO()), 3)) },
      { id: 'inc', label: 'Include the end date (count both days)', type: 'checkbox', value: false }
    ],
    compute(v) {
      const r = diff(v.a, v.b, v.inc === true || v.inc === 'true' || v.inc === 'on'), y = r.ymd;
      const parts = [y.years && y.years + ' year' + (y.years > 1 ? 's' : ''), y.months && y.months + ' month' + (y.months > 1 ? 's' : ''), (y.days || (!y.years && !y.months)) && y.days + ' day' + (y.days === 1 ? '' : 's')].filter(Boolean);
      return { items: [{ label: 'Difference', value: parts.join(', ') }, { label: 'Total days', value: L.fmt(r.days, 0) },
        { label: 'Weeks', value: Math.floor(r.days / 7) + ' week' + (Math.floor(r.days / 7) === 1 ? '' : 's') + ' ' + (r.days % 7) + ' day' + (r.days % 7 === 1 ? '' : 's') }, { label: 'Weekdays (Mon–Fri)', value: L.fmt(r.weekdays, 0) },
        { label: 'Weekend days', value: L.fmt(r.weekend, 0) }, { label: 'Total hours', value: L.fmt(r.days * 24, 0) },
        { label: 'Total months', value: L.fmt(y.years * 12 + y.months, 0) + (y.days ? ' and ' + y.days + ' day' + (y.days === 1 ? '' : 's') : '') }],
        note: r.swapped ? 'The end date was before the start date, so they were swapped.' : '' };
    }
  };
  return { meta, spec, diff };
});
