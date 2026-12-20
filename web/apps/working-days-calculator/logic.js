(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'working-days-calculator', name: 'Working Days Calculator', tagline: 'Business days between dates excluding holidays',
    features: ['Counts both dates by default, like Excel NETWORKDAYS', 'Weekend of Saturday and Sunday, Sunday only, Friday only or Friday and Saturday',
      'Your own holiday list (Eid dates move every year, so add them yourself)', 'Shows which holidays fell on working days and which on weekends'] };

  const WEEKENDS = { '0,6': 'Saturday and Sunday', '0': 'Sunday only', '5': 'Friday only', '5,6': 'Friday and Saturday', '6': 'Saturday only' };

  function dateOrToday(s, label) { return L.parseDate(String(s || '').trim() || L.todayISO(), label); }

  /** "2026-12-25 Quaid-e-Azam Day" lines -> Map(iso -> name). */
  function parseHolidays(text) {
    const out = new Map();
    L.lines(text).forEach((line, i) => {
      const t = line.trim();
      if (!t || t.startsWith('#')) return;
      const m = /^(\S+?)[:,]?(?:\s+(.*))?$/.exec(t);
      const d = L.parseDate(m[1], `holiday on line ${i + 1}`);
      if (out.size >= 1000) L.fail('Use at most 1,000 holidays.');
      const iso = L.formatDate(d), name = (m[2] || '').trim().replace(/^[-–:,]\s*/, '');
      if (!out.has(iso) || name) out.set(iso, name || out.get(iso) || 'Holiday');
    });
    return out;
  }

  function count(start, end, weekend, holidays, includeStart) {
    if (end < start) L.fail('The end date is before the start date.');
    const span = L.daysBetween(start, end);
    if (span > 36600) L.fail('Use a range of at most 100 years.');
    const off = new Set(weekend);
    let work = 0, weekendDays = 0, days = 0;
    const hol = [];
    for (let i = includeStart ? 0 : 1; i <= span; i++) {
      const d = L.addDays(start, i), iso = L.formatDate(d);
      days++;
      const isWeekend = off.has(d.getUTCDay());
      if (isWeekend) weekendDays++;
      if (holidays.has(iso)) hol.push({ iso, d, name: holidays.get(iso), counted: !isWeekend });
      if (!isWeekend && !holidays.has(iso)) work++;
    }
    return { work, weekendDays, days, hol, holOnWork: hol.filter(h => h.counted).length };
  }

  const spec = {
    inputs: [
      { id: 'start', label: 'Start date (blank = today)', type: 'date', value: '2026-12-01' },
      { id: 'end', label: 'End date (blank = today)', type: 'date', value: '2026-12-31' },
      { id: 'weekend', label: 'Weekend', type: 'select', value: '0,6', options: Object.keys(WEEKENDS).map(k => ({ value: k, label: WEEKENDS[k] })) },
      { id: 'holidays', label: 'Holidays (one per line: YYYY-MM-DD and a name)', type: 'textarea', rows: 6,
        value: '2026-12-25 Quaid-e-Azam Day\n2027-02-05 Kashmir Solidarity Day\n2027-03-23 Pakistan Day\n2027-05-01 Labour Day\n2027-08-14 Independence Day',
        help: 'Fixed-date Pakistani holidays as examples. Add Eid, Ashura and other moon-sighting holidays once they are announced.' },
      { id: 'includeStart', label: 'Count the start date too', type: 'checkbox', value: true }
    ],
    compute(v) {
      const start = dateOrToday(v.start, 'Start date'), end = dateOrToday(v.end, 'End date');
      const wk = v.weekend === undefined || v.weekend === '' ? '0,6' : String(v.weekend);
      if (!Object.hasOwn(WEEKENDS, wk)) L.fail('Choose the weekend days.');
      const holidays = parseHolidays(v.holidays || '');
      const r = count(start, end, wk.split(',').map(Number), holidays, v.includeStart !== false);
      const perWeek = 7 - wk.split(',').length;
      return {
        items: [
          { label: 'Working days', value: L.fmt(r.work, 0) },
          { label: 'Calendar days counted', value: L.fmt(r.days, 0) },
          { label: 'Weekend days', value: L.fmt(r.weekendDays, 0) },
          { label: 'Holidays on working days', value: L.fmt(r.holOnWork, 0) + (r.hol.length > r.holOnWork ? ` (${r.hol.length - r.holOnWork} more fell on a weekend)` : '') },
          { label: 'In working weeks', value: `${Math.floor(r.work / perWeek)} weeks and ${r.work % perWeek} days (${perWeek}-day weeks)` },
          { label: 'From', value: `${L.longDate(start)} to ${L.longDate(end)}` }
        ],
        table: { caption: 'Holidays in this range', columns: ['Date', 'Day', 'Holiday', 'Effect'],
          rows: r.hol.map(h => [h.iso, L.WEEKDAYS[h.d.getUTCDay()], h.name, h.counted ? 'Working day removed' : 'Already a weekend']) },
        note: r.hol.length ? '' : 'No holidays from your list fall in this range.'
      };
    }
  };
  return { meta, spec, count, parseHolidays };
});
