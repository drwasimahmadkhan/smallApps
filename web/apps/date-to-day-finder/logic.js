(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'date-to-day-finder', name: 'Date to Day Finder', tagline: 'Weekday of any date',
    features: ['Weekday of any date from year 1 to 9999 (Gregorian calendar)', 'Which weekday of the month it is, like the 2nd Thursday of August',
      'Day of the year, ISO week number and days from today', 'The same date in the coming years, e.g. what day your birthday falls on'] };

  const ORD = ['1st', '2nd', '3rd', '4th', '5th'];

  /** ISO 8601 week: weeks start on Monday and week 1 holds the year's first Thursday. */
  function isoWeek(dt) {
    const thursday = L.addDays(dt, 3 - (dt.getUTCDay() + 6) % 7);
    const y = thursday.getUTCFullYear();
    return { week: 1 + Math.floor(L.daysBetween(L.parseDate(String(y).padStart(4, '0') + '-01-01'), thursday) / 7), year: y };
  }
  function dayOfYear(dt) { return L.daysBetween(L.parseDate(String(dt.getUTCFullYear()).padStart(4, '0') + '-01-01'), dt) + 1; }

  function describe(dt) {
    const y = dt.getUTCFullYear(), m = dt.getUTCMonth(), d = dt.getUTCDate();
    const wd = L.WEEKDAYS[dt.getUTCDay()];
    const nth = Math.ceil(d / 7), last = d + 7 > L.daysInMonth(y, m);
    return { weekday: wd, nth: `${ORD[nth - 1]}${last && nth >= 4 ? ' (and last)' : ''} ${wd} of ${L.MONTHS[m]}`, doy: dayOfYear(dt), daysInYear: L.isLeapYear(y) ? 366 : 365, iso: isoWeek(dt) };
  }

  const spec = {
    inputs: [
      { id: 'date', label: 'Date', type: 'date', value: '1947-08-14' },
      { id: 'years', label: 'Show the same date in the next (years)', type: 'number', value: '5' },
      { id: 'today', label: 'Today', type: 'date', value: () => L.todayISO() }
    ],
    compute(v) {
      const dt = L.parseDate(v.date, 'Date');
      const today = L.parseDate(v.today, 'Today');
      const years = L.num(v.years, 'Years to show', { integer: true, min: 0, max: 50 });
      const r = describe(dt);
      const diff = L.daysBetween(today, dt);
      const y = dt.getUTCFullYear(), m = dt.getUTCMonth(), d = dt.getUTCDate();
      const rows = [];
      const iso = (yy, mm, day) => `${String(yy).padStart(4, '0')}-${String(mm + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
      for (let k = 1; k <= years && y + k <= 9999; k++) {
        const yy = y + k;
        if (m === 1 && d === 29 && !L.isLeapYear(yy)) { rows.push([String(yy), 'no 29 February', '28 Feb is a ' + L.WEEKDAYS[L.parseDate(iso(yy, 1, 28)).getUTCDay()]]); continue; }
        const dd = L.parseDate(iso(yy, m, d));
        rows.push([String(yy), L.formatDate(dd), L.WEEKDAYS[dd.getUTCDay()]]);
      }
      return {
        items: [
          { label: 'Day of the week', value: r.weekday, highlight: true },
          { label: 'Date', value: L.longDate(dt) },
          { label: 'In its month', value: r.nth },
          { label: 'Day of the year', value: `${r.doy} of ${r.daysInYear}` + (r.daysInYear === 366 ? ' (leap year)' : '') },
          { label: 'ISO week', value: `week ${r.iso.week} of ${r.iso.year}` },
          { label: 'From today', value: diff === 0 ? 'today' : diff > 0 ? `in ${L.fmt(diff, 0)} day${diff === 1 ? '' : 's'}` : `${L.fmt(-diff, 0)} day${diff === -1 ? '' : 's'} ago` }
        ],
        table: rows.length ? { caption: 'The same date in later years', columns: ['Year', 'Date', 'Weekday'], rows } : undefined,
        note: y < 1583 ? 'Dates before the Gregorian calendar began (October 1582) are shown in the Gregorian calendar extended backwards; historical records from then used the Julian calendar.' : ''
      };
    }
  };
  return { meta, spec, isoWeek, describe };
});
