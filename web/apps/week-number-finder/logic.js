(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'week-number-finder', name: 'Week Number Finder', tagline: 'ISO week number of any date',
    features: ['ISO 8601 week (weeks start Monday; week 1 holds the first Thursday)', 'Handles the days around New Year that belong to the other year\'s week',
      'Monday-to-Sunday dates of that week and whether the year has 52 or 53 weeks', 'Reverse lookup: the dates of any week number, plus the US (Sunday-start) week number for comparison'] };

  const isoDay = d => d.getUTCDay() || 7; // Monday 1 ... Sunday 7
  function dayOfYear(d) { return L.daysBetween(new Date(Date.UTC(d.getUTCFullYear(), 0, 1)), d) + 1; }

  /** ISO week: the week belongs to the year of its Thursday. */
  function isoWeek(d) {
    const thu = L.addDays(d, 4 - isoDay(d));
    return { year: thu.getUTCFullYear(), week: Math.floor((dayOfYear(thu) - 1) / 7) + 1, weekday: isoDay(d) };
  }
  function weeksInYear(y) { return isoWeek(new Date(Date.UTC(y, 11, 28))).week; } // 28 Dec is always in the last week
  function mondayOf(year, week) {
    const jan4 = new Date(Date.UTC(year, 0, 4));
    return L.addDays(jan4, -(isoDay(jan4) - 1) + (week - 1) * 7);
  }
  /** US / Excel WEEKNUM(date, 1): weeks start Sunday, week 1 holds 1 January. */
  function usWeek(d) {
    const jan1 = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
    return Math.floor((dayOfYear(d) - 1 + jan1.getUTCDay()) / 7) + 1;
  }

  const fmtShort = d => `${L.WEEKDAYS[d.getUTCDay()].slice(0, 3)} ${d.getUTCDate()} ${L.MONTHS[d.getUTCMonth()].slice(0, 3)} ${d.getUTCFullYear()}`;
  const label = w => `${w.year}-W${String(w.week).padStart(2, '0')}`;

  const spec = {
    inputs: [
      { id: 'date', label: 'Date (blank = today)', type: 'date', value: '' },
      { id: 'year', label: 'Or look up a week: year', type: 'number', value: '', placeholder: 'e.g. 2027' },
      { id: 'week', label: 'Week number', type: 'number', value: '', placeholder: '1 to 53' }
    ],
    compute(v) {
      const yText = String(v.year === undefined ? '' : v.year).trim(), wText = String(v.week === undefined ? '' : v.week).trim();
      let d, mode = 'date';
      if (yText || wText) {
        if (!yText || !wText) L.fail('To look up a week, fill in both the year and the week number.');
        if (!/^\d{4}$/.test(yText)) L.fail('Enter the year as four digits, like 2027.');
        if (!/^\d{1,2}$/.test(wText)) L.fail('Enter the week as a whole number from 1 to 53.');
        const y = L.num(yText, 'Year', { integer: true, min: 1583, max: 9998 });
        const w = L.num(wText, 'Week number', { integer: true, min: 1, max: 53 });
        if (w > weeksInYear(y)) L.fail(`${y} has only ${weeksInYear(y)} ISO weeks.`);
        d = mondayOf(y, w); mode = 'week';
      } else {
        d = L.parseDate(String(v.date || '').trim() || L.todayISO(), 'Date');
        if (d.getUTCFullYear() < 1583 || d.getUTCFullYear() > 9998) L.fail('Use a date between the years 1583 and 9998.');
      }
      const w = isoWeek(d);
      const mon = L.addDays(d, 1 - w.weekday);
      const days = Array.from({ length: 7 }, (_, i) => L.addDays(mon, i));
      return {
        items: [
          { label: mode === 'week' ? 'Week' : 'ISO week', value: `Week ${w.week} of ${w.year} (${label(w)})` },
          { label: 'Runs', value: `${fmtShort(days[0])} to ${fmtShort(days[6])}` },
          { label: mode === 'week' ? 'Starts on' : 'Date', value: L.longDate(d) + (mode === 'date' ? ` (day ${w.weekday} of the ISO week, ${label(w)}-${w.weekday})` : '') },
          { label: `Weeks in ISO year ${w.year}`, value: String(weeksInYear(w.year)) },
          { label: 'US week number (Sunday start, Excel WEEKNUM)', value: mode === 'date' ? `${usWeek(d)} of ${d.getUTCFullYear()}` : '—' },
          { label: 'Day of the year', value: mode === 'date' ? String(dayOfYear(d)) : '—' }
        ],
        table: { caption: `Days of ${label(w)}`, columns: ['Day', 'Date'], rows: days.map(x => [L.WEEKDAYS[x.getUTCDay()], L.formatDate(x)]) },
        note: w.year !== d.getUTCFullYear() ? `This date belongs to week ${w.week} of ${w.year}, not ${d.getUTCFullYear()}: ISO weeks give the days around New Year to the year that owns their Thursday.` : ''
      };
    }
  };
  return { meta, spec, isoWeek, weeksInYear, mondayOf, usWeek };
});
