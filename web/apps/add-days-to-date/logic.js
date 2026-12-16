(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'add-days-to-date', name: 'Add Days to Date', tagline: 'Date after adding or subtracting days',
    features: ['Add or subtract days, weeks, months or years', 'Business days option skips weekends', 'Shows the weekday'] };
  function shift(iso, n, unit, weekendDays) {
    const d = L.parseDate(iso, 'Date');
    switch (unit) {
      case 'days': return L.addDays(d, n);
      case 'weeks': return L.addDays(d, 7 * n);
      case 'months': return L.addMonths(d, n);
      case 'years': return L.addMonths(d, 12 * n);
      case 'business': {
        const off = new Set(weekendDays || [0, 6]); let cur = d, left = Math.abs(n); const step = n < 0 ? -1 : 1;
        while (left > 0) { cur = L.addDays(cur, step); if (!off.has(cur.getUTCDay())) left--; }
        return cur;
      }
      default: L.fail('Choose what to add.');
    }
  }
  const spec = {
    inputs: [
      { id: 'date', label: 'Start date', type: 'date', value: L.todayISO() },
      { id: 'n', label: 'Amount (use minus to go back)', type: 'number', value: '90' },
      { id: 'unit', label: 'Unit', type: 'select', value: 'days', options: [{ value: 'days', label: 'Days' }, { value: 'business', label: 'Business days' }, { value: 'weeks', label: 'Weeks' }, { value: 'months', label: 'Months' }, { value: 'years', label: 'Years' }] },
      { id: 'weekend', label: 'Weekend (for business days)', type: 'select', value: '0,6', options: [{ value: '0,6', label: 'Saturday and Sunday' }, { value: '0', label: 'Sunday only' }, { value: '5', label: 'Friday only' }, { value: '5,6', label: 'Friday and Saturday' }] }
    ],
    compute(v) {
      const n = L.num(v.n, 'Amount', { integer: true, min: -100000, max: 100000 });
      const wk = String(v.weekend === undefined ? '0,6' : v.weekend).split(',').map(Number);
      if (v.unit === 'business' && wk.some(d => !Number.isInteger(d) || d < 0 || d > 6)) L.fail('Choose the weekend days.');
      const r = shift(v.date, n, v.unit, wk);
      if (r.getUTCFullYear() < 1 || r.getUTCFullYear() > 9999) L.fail('The result is outside the years 1 to 9999.');
      const start = L.parseDate(v.date, 'Date');
      return { items: [{ label: 'Result', value: L.longDate(r) }, { label: 'Date', value: L.formatDate(r) }, { label: 'Calendar days from start', value: L.fmt(L.daysBetween(start, r), 0) },
        { label: 'Start date was', value: L.longDate(start) }] };
    }
  };
  return { meta, spec, shift };
});
