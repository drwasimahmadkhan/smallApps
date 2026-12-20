(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'simple-calendar',
    name: 'Simple Calendar',
    tagline: 'Month calendar with notes per day',
    features: ['A month grid starting on Monday or Sunday, with today marked like [17]',
      'Notes for any day (several on one day are fine); days with notes show a dot per note',
      'The month\'s notes listed in date order, and your next note from today with how many days away',
      'Saved in this browser; copy or download the month\'s notes as text',
      'Leap years and month lengths are exact (29 February 2028 is there, 2027 is not)']
  };
  const SHORT_DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const str = x => String(x === undefined || x === null ? '' : x).trim();
  const thisMonth = () => L.todayISO().slice(0, 7);

  function parseMonth(s) {
    const t = str(s);
    const m = /^(\d{4})-(\d{1,2})$/.exec(t);
    if (!m || +m[2] < 1 || +m[2] > 12) L.fail('Enter the month as YYYY-MM, like 2026-12.');
    if (+m[1] < 1900 || +m[1] > 2200) L.fail('The month must be between the years 1900 and 2200.');
    return { y: +m[1], m0: +m[2] - 1 };
  }

  /** Weeks of the month as arrays of 7 day numbers (null outside the month). weekStart: 1 = Monday, 0 = Sunday. */
  function monthGrid(y, m0, weekStart) {
    const first = L.utcDate(y, m0, 1).getUTCDay();
    const lead = (first - weekStart + 7) % 7;
    const days = L.daysInMonth(y, m0);
    const cells = Array(lead).fill(null);
    for (let d = 1; d <= days; d++) cells.push(d);
    while (cells.length % 7) cells.push(null);
    const weeks = [];
    for (let i = 0; i < cells.length; i += 7) weeks.push(cells.slice(i, i + 7));
    return weeks;
  }

  function readNotes(rows) {
    return rows.map((r, i) => {
      const ds = str(r.date), text = str(r.note);
      if (!ds && !text) return null;
      if (!ds) L.fail(`Note ${i + 1}: choose the day.`);
      if (!text) L.fail(`Note ${i + 1}: write the note.`);
      if (text.length > 300) L.fail(`Note ${i + 1}: keep it under 300 characters.`);
      return { d: L.parseDate(ds, `the day of note ${i + 1}`, { minYear: 1900, maxYear: 2200 }), text, row: i };
    }).filter(Boolean).sort((a, b) => a.d - b.d || a.row - b.row);
  }

  const spec = {
    inputs: [
      { id: 'month', label: 'Month (YYYY-MM)', type: 'text', value: thisMonth, placeholder: '2026-12' },
      { id: 'weekStart', label: 'Weeks start on', type: 'select', value: '1', options: [{ value: '1', label: 'Monday' }, { value: '0', label: 'Sunday' }] },
      { id: 'notes', label: 'Notes', type: 'rows', rowName: 'note', columns: [
        { id: 'date', label: 'Day', type: 'date' },
        { id: 'note', label: 'Note', placeholder: 'Ammi\'s doctor, 4 pm' }], value: [] },
      { id: 'today', label: 'Today (leave blank to use this device\'s date)', type: 'date', value: '' }
    ],
    compute(v) {
      const { y, m0 } = parseMonth(v.month);
      const ws = Number(L.choice({ 1: 1, 0: 0 }, str(v.weekStart), 'first day of the week'));
      const today = L.parseDate(str(v.today) || L.todayISO(), 'Today', { minYear: 1900, maxYear: 2200 });
      const rows = Array.isArray(v.notes) ? v.notes : [];
      if (rows.length > 5000) L.fail('Keep the calendar under 5,000 notes.');
      const notes = readNotes(rows);
      const inMonth = notes.filter(n => n.d.getUTCFullYear() === y && n.d.getUTCMonth() === m0);
      const perDay = {};
      for (const n of inMonth) perDay[n.d.getUTCDate()] = (perDay[n.d.getUTCDate()] || 0) + 1;
      const isToday = d => today.getUTCFullYear() === y && today.getUTCMonth() === m0 && today.getUTCDate() === d;
      const cell = d => (d === null ? '' : (isToday(d) ? `[${d}]` : String(d)) + (perDay[d] ? ' ' + '•'.repeat(Math.min(3, perDay[d])) + (perDay[d] > 3 ? '+' : '') : ''));
      const headers = ws === 1 ? SHORT_DAYS.slice(1).concat(SHORT_DAYS[0]) : SHORT_DAYS.slice();
      const weeks = monthGrid(y, m0, ws);
      const upcoming = notes.find(n => n.d >= today);
      const away = upcoming ? L.daysBetween(today, upcoming.d) : null;
      const dayName = d => `${SHORT_DAYS[d.getUTCDay()]} ${d.getUTCDate()} ${L.MONTHS[d.getUTCMonth()].slice(0, 3)}`;
      const items = [
        { label: `${L.MONTHS[m0]} ${y}`, value: `${L.daysInMonth(y, m0)} days, starts on ${L.WEEKDAYS[L.utcDate(y, m0, 1).getUTCDay()]}` },
        { label: 'Notes this month', value: inMonth.length ? `${inMonth.length} on ${Object.keys(perDay).length} day${Object.keys(perDay).length === 1 ? '' : 's'}` : 'None yet' },
        { label: 'Next note from today', value: upcoming ? `${dayName(upcoming.d)} ${upcoming.d.getUTCFullYear()}: ${upcoming.text} (${away === 0 ? 'today' : away === 1 ? 'tomorrow' : `in ${away} days`})` : 'Nothing coming up' }
      ];
      const other = notes.length - inMonth.length;
      if (other) items.push({ label: 'Notes in other months', value: String(other) });
      return {
        items,
        table: { caption: `${L.MONTHS[m0]} ${y}`, columns: headers, rows: weeks.map(w => w.map(cell)) },
        text: inMonth.length ? inMonth.map(n => `${dayName(n.d)}: ${n.text}`).join('\n') : `No notes in ${L.MONTHS[m0]} ${y}.`,
        filename: `calendar-${y}-${String(m0 + 1).padStart(2, '0')}.txt`,
        note: 'Saved in this browser only. A dot marks each note on a day; [ ] marks today. The calendar does not remind you: the page cannot alert when it is closed.'
      };
    }
  };
  return { meta, spec, monthGrid, parseMonth, readNotes };
});
