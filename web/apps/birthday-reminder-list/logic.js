(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'birthday-reminder-list', name: 'Birthday Reminder List', tagline: 'Upcoming birthdays with ages',
    features: ['Family and friends\' birthdays sorted by which comes next', 'The age each person turns (year optional: "03-08" works too)',
      'Days to go, the weekday, and the date to start planning a gift', '29 February birthdays on 28 Feb or 1 Mar in other years, your choice', 'Download the list'] };

  const LEAP = { feb28: '28 February', mar1: '1 March' };
  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;

  /** "1990-12-25" or "12-25" (year unknown) -> { year|null, m0, d }. */
  function readBirthday(text, label) {
    const s = String(text === undefined || text === null ? '' : text).trim();
    let m = /^(\d{2})-(\d{2})$/.exec(s);
    if (m) {
      const dt = L.parseDate(`2000-${m[1]}-${m[2]}`, label); // 2000 is a leap year, so 02-29 is allowed
      return { year: null, m0: dt.getUTCMonth(), d: dt.getUTCDate() };
    }
    if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) L.fail(`Enter ${label} as YYYY-MM-DD, or MM-DD if you do not know the year.`);
    const dt = L.parseDate(s, label, { minYear: 1880, maxYear: 2200 });
    return { year: dt.getUTCFullYear(), m0: dt.getUTCMonth(), d: dt.getUTCDate() };
  }

  /** The birthday in a given year (29 Feb moved in common years). */
  function inYear(b, y, leapRule) {
    if (b.m0 === 1 && b.d === 29 && !L.isLeapYear(y)) return leapRule === 'mar1' ? L.utcDate(y, 2, 1) : L.utcDate(y, 1, 28);
    return L.utcDate(y, b.m0, b.d);
  }

  /** The next birthday on or after today. */
  function next(b, today, leapRule) {
    let y = today.getUTCFullYear();
    let dt = inYear(b, y, leapRule);
    if (dt < today) { y++; dt = inYear(b, y, leapRule); }
    return { date: dt, year: y };
  }

  const spec = {
    inputs: [
      { id: 'people', label: 'Birthdays', type: 'rows', rowName: 'person', columns: [
        { id: 'name', label: 'Name' }, { id: 'born', label: 'Birthday (YYYY-MM-DD or MM-DD)', placeholder: '1990-12-25' }],
        value: [{ name: 'Ali', born: '1990-12-25' }, { name: 'Bilal', born: '1985-12-17' }, { name: 'Sara', born: '2000-02-29' }, { name: 'Ammi', born: '03-08' }, { name: 'Zain', born: '2025-01-05' }] },
      { id: 'today', label: 'Today', type: 'date', value: () => L.todayISO() },
      { id: 'within', label: 'Show birthdays in the next (days)', type: 'number', value: '365' },
      { id: 'remind', label: 'Remind me this many days before', type: 'number', value: '7' },
      { id: 'leap', label: '29 February birthdays in other years', type: 'select', value: 'feb28', options: Object.keys(LEAP).map(k => ({ value: k, label: LEAP[k] })) }
    ],
    compute(v) {
      const today = L.parseDate(v.today, 'today', { minYear: 1900, maxYear: 2200 });
      const within = L.num(v.within, 'Days to show', { integer: true, min: 0, max: 366 });
      const remind = L.num(v.remind, 'Days before to remind', { integer: true, min: 0, max: 90 });
      L.choice(LEAP, v.leap, '29 February option');
      const rows = (v.people || []).filter(p => !blank(p.name) || !blank(p.born));
      if (!rows.length) L.fail('Add at least one name with a birthday.');
      if (rows.length > 1000) L.fail('Enter at most 1,000 birthdays.');
      const list = rows.map((p, i) => {
        const name = String(p.name || '').trim() || `Person ${i + 1}`;
        if (blank(p.born)) L.fail(`Enter a birthday for ${name}.`);
        const b = readBirthday(p.born, `${name}'s birthday`);
        if (b.year !== null && L.utcDate(b.year, b.m0, b.d) > today) L.fail(`${name}'s birthday is after today. Check the year.`);
        const n = next(b, today, v.leap);
        const days = L.daysBetween(today, n.date);
        const age = b.year === null ? null : n.year - b.year;
        const remindOn = L.addDays(n.date, -remind);
        return { name, days, date: n.date, age, remindOn };
      }).sort((a, b) => a.days - b.days || a.name.localeCompare(b.name));
      const shown = list.filter(x => x.days <= within);
      const todays = list.filter(x => x.days === 0);
      const first = list[0];
      const turns = x => (x.age === null ? '' : x.age === 0 ? ' (born today)' : `, turns ${x.age}`);
      const items = [
        { label: 'Next birthday', value: first.days === 0 ? `${first.name} today${turns(first)}` : `${first.name} in ${plural(first.days, 'day')}, ${L.longDate(first.date)}${turns(first)}` },
        { label: 'Today', value: todays.length ? todays.map(x => x.name + (x.age === null ? '' : ` (${x.age})`)).join(', ') : 'no birthdays' },
        { label: `In the next ${plural(within, 'day')}`, value: plural(shown.length, 'birthday') },
        { label: 'Start planning now', value: list.filter(x => x.days > 0 && x.remindOn <= today).map(x => x.name).join(', ') || 'nobody yet' }
      ];
      return {
        items,
        table: { caption: 'Upcoming birthdays', columns: ['Name', 'Next birthday', 'Day', 'In', 'Turns', 'Remind on'],
          rows: shown.map(x => [x.name, L.formatDate(x.date), L.WEEKDAYS[x.date.getUTCDay()], x.days === 0 ? 'today' : plural(x.days, 'day'),
            x.age === null ? '—' : String(x.age), x.days === 0 ? '—' : x.remindOn <= today ? 'now' : L.formatDate(x.remindOn)]) },
        note: list.length > shown.length ? `${plural(list.length - shown.length, 'more birthday')} come${list.length - shown.length === 1 ? 's' : ''} later than ${plural(within, 'day')} from today.` : ''
      };
    }
  };
  return { meta, spec, readBirthday, next };
});
