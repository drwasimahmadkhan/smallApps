(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'leap-year-checker', name: 'Leap Year Checker', tagline: 'Check leap years and list them',
    features: ['Says whether a year is a leap year and which rule decides it (by 4, by 100, by 400)', 'Previous and next leap year, days in the year and in February',
      'Lists every leap year between two years with a count', 'Gregorian calendar rules (used in Pakistan and most of the world)'] };

  const isLeap = L.isLeapYear;

  function reason(y) {
    if (y % 400 === 0) return `${y} divides by 400, so it is a leap year (century years are leap only when they divide by 400).`;
    if (y % 100 === 0) return `${y} divides by 100 but not by 400, so it is not a leap year.`;
    if (y % 4 === 0) return `${y} divides by 4 and not by 100, so it is a leap year.`;
    return `${y} does not divide by 4, so it is not a leap year.`;
  }

  function nextLeap(y, step) { let x = y + step; while (!isLeap(x)) x += step; return x; }

  function between(from, to) { const out = []; for (let y = from; y <= to; y++) if (isLeap(y)) out.push(y); return out; }

  const spec = {
    inputs: [
      { id: 'year', label: 'Year to check', type: 'number', value: () => L.todayISO().slice(0, 4) },
      { id: 'from', label: 'List leap years from', type: 'number', value: '2000' },
      { id: 'to', label: 'to', type: 'number', value: '2050' }
    ],
    compute(v) {
      const y = L.num(v.year, 'Year to check', { integer: true, min: 1, max: 9999 });
      const from = L.num(v.from, 'the first year of the list', { integer: true, min: 1, max: 9999 });
      const to = L.num(v.to, 'the last year of the list', { integer: true, min: 1, max: 9999 });
      if (to < from) L.fail('The list must end on or after the year it starts.');
      const leap = isLeap(y);
      const list = between(from, to);
      const items = [
        { label: String(y), value: leap ? 'Leap year' : 'Not a leap year' },
        { label: 'Why', value: reason(y) },
        { label: 'Days in the year / in February', value: leap ? '366 / 29' : '365 / 28' },
        { label: 'Previous leap year', value: y > 4 ? String(nextLeap(y, -1)) : 'none before year 4' },
        { label: 'Next leap year', value: String(nextLeap(y, 1)) },
        { label: `Leap years ${from} to ${to}`, value: `${list.length} of ${to - from + 1} years` }
      ];
      if (y < 1583) items.push({ label: 'Note', value: 'Before 1582 most of Europe used the Julian calendar, where every 4th year was a leap year; this uses Gregorian rules throughout.' });
      return {
        items,
        text: list.length ? list.join(', ') : 'No leap years in this range.',
        table: { caption: `Leap years from ${from} to ${to}`, columns: ['#', 'Leap year', '29 February falls on'],
          rows: list.map((x, i) => [String(i + 1), String(x), L.WEEKDAYS[L.utcDate(x, 1, 29).getUTCDay()]]), limit: 500 }
      };
    }
  };
  return { meta, spec, reason, between, nextLeap };
});
