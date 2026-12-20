(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'habit-tracker', name: 'Habit Tracker', tagline: 'Daily habits with streaks and a calendar view',
    features: ['Log a day by typing the habits you did (names or numbers)', 'Current streak (today not done yet still counts until midnight) and best streak',
      'Month calendar with a mark for each habit', 'How many days of the month each habit was done', 'Saved in this browser between visits'] };

  const MARK = '✓', MISS = '·';
  const blank = x => x === undefined || x === null || String(x).trim() === '';

  function parseHabits(text) {
    const list = L.lines(text).map(s => s.trim()).filter(Boolean);
    if (!list.length) L.fail('Write at least one habit, one per line.');
    if (list.length > 12) L.fail('Track at most 12 habits.');
    const seen = new Set();
    for (const h of list) {
      if (h.length > 40) L.fail(`Keep habit names short: "${h.slice(0, 20)}..." is over 40 characters.`);
      if (/^\d+$/.test(h)) L.fail(`"${h}" is only a number. Give the habit a name.`);
      if (seen.has(h.toLowerCase())) L.fail(`"${h}" is listed twice.`);
      seen.add(h.toLowerCase());
    }
    return list;
  }

  /** Log rows -> Map ISO date -> Set of habit indexes. */
  function parseLog(rows, habits, today) {
    const byName = new Map(habits.map((h, i) => [h.toLowerCase(), i]));
    const days = new Map(), later = new Set();
    rows.forEach((r, k) => {
      if (blank(r.date) && blank(r.done)) return;
      const d = L.parseDate(r.date, `the date on log line ${k + 1}`, { minYear: 2000, maxYear: 2200 });
      const iso = L.formatDate(d);
      if (d > today) { later.add(iso); return; } // looking back from an earlier "today": later days are left out
      const set = days.get(iso) || new Set();
      for (const part of String(r.done || '').split(/[,;]+/).map(s => s.trim()).filter(Boolean)) {
        let i;
        if (/^\d+$/.test(part)) {
          i = Number(part) - 1;
          if (i < 0 || i >= habits.length) L.fail(`Log line ${k + 1}: there is no habit number ${part} (you have ${habits.length}).`);
        } else {
          i = byName.has(part.toLowerCase()) ? byName.get(part.toLowerCase()) : habits.findIndex(h => h.toLowerCase().startsWith(part.toLowerCase()));
          if (i < 0) L.fail(`Log line ${k + 1}: "${part}" is not one of your habits.`);
          const starts = habits.filter(h => h.toLowerCase().startsWith(part.toLowerCase()));
          if (!byName.has(part.toLowerCase()) && starts.length > 1) L.fail(`Log line ${k + 1}: "${part}" could be ${starts.join(' or ')}. Type more of the name.`);
        }
        set.add(i);
      }
      days.set(iso, set);
    });
    days.later = later.size;
    return days;
  }

  function streaks(days, idx, today) {
    const done = d => { const s = days.get(L.formatDate(d)); return !!s && s.has(idx); };
    let cur = 0, d = done(today) ? today : L.addDays(today, -1);
    while (done(d)) { cur++; d = L.addDays(d, -1); }
    const dates = [...days.keys()].filter(k => days.get(k).has(idx)).sort();
    let best = 0, run = 0, prev = null;
    for (const k of dates) {
      const dt = L.parseDate(k);
      run = prev && L.daysBetween(prev, dt) === 1 ? run + 1 : 1;
      best = Math.max(best, run); prev = dt;
    }
    return { cur, best, total: dates.length, today: done(today) };
  }

  const spec = {
    inputs: [
      { id: 'habits', label: 'Your habits (one per line)', type: 'textarea', rows: 4, value: 'Walk 30 minutes\nRead 10 pages\nNo sugar' },
      { id: 'today', label: 'Today', type: 'date', value: () => L.todayISO() },
      { id: 'month', label: 'Month to show (YYYY-MM, blank = this month)', type: 'text', value: '' },
      { id: 'log', label: 'Log: date and the habits done that day', type: 'rows', rowName: 'day', columns: [
        { id: 'date', label: 'Date', type: 'date' }, { id: 'done', label: 'Done (names or numbers, comma separated)', placeholder: 'Walk, Read' }],
        value: [{ date: '2026-12-01', done: 'Walk, Read' }, { date: '2026-12-02', done: '1, 2, 3' }, { date: '2026-12-03', done: 'Walk, No sugar' }, { date: '2026-12-04', done: 'Walk, Read, No sugar' }, { date: '2026-12-06', done: 'Read' }] }
    ],
    compute(v) {
      const habits = parseHabits(v.habits);
      const today = L.parseDate(blank(v.today) ? L.todayISO() : v.today, 'today', { minYear: 2000, maxYear: 2200 });
      const rows = v.log || [];
      if (rows.length > 3700) L.fail('The log is too long (over 10 years of days).');
      const days = parseLog(rows, habits, today);
      let y = today.getUTCFullYear(), m0 = today.getUTCMonth();
      if (!blank(v.month)) {
        const mm = /^(\d{4})-(\d{1,2})$/.exec(String(v.month).trim());
        if (!mm) L.fail('Write the month like 2026-12.');
        y = L.num(mm[1], 'Year', { integer: true, min: 2000, max: 2200 }); m0 = L.num(mm[2], 'Month', { integer: true, min: 1, max: 12 }) - 1;
      }
      const first = L.utcDate(y, m0, 1), len = L.daysInMonth(y, m0);
      const monthName = `${L.MONTHS[m0]} ${y}`;
      const lastCounted = today < first ? 0 : Math.min(len, L.daysBetween(first, today) + 1); // days of the month up to today
      const stats = habits.map((h, i) => {
        const s = streaks(days, i, today);
        let inMonth = 0;
        for (let d = 1; d <= len; d++) { const set = days.get(L.formatDate(L.utcDate(y, m0, d))); if (set && set.has(i)) inMonth++; }
        return Object.assign({ name: h, inMonth }, s);
      });
      const items = stats.map(s => ({ label: s.name, value: `streak ${s.cur} day${s.cur === 1 ? '' : 's'}${s.cur && !s.today ? ' (not done today yet)' : ''} · best ${s.best} · ${monthName}: ${s.inMonth} of ${lastCounted || len} days` }));
      items.unshift({ label: 'Today', value: `${stats.filter(s => s.today).length} of ${habits.length} habits done (${L.formatDate(today)})`, highlight: true });
      if (days.later) items.push({ label: 'Not counted', value: `${days.later} logged day${days.later === 1 ? '' : 's'} after ${L.formatDate(today)}` });
      // Calendar grid, weeks starting Monday
      const lead = (first.getUTCDay() + 6) % 7;
      const cells = Array(lead).fill('');
      for (let d = 1; d <= len; d++) {
        const dt = L.utcDate(y, m0, d);
        const set = days.get(L.formatDate(dt));
        cells.push(dt > today ? String(d) : `${d} ${habits.map((h, i) => (set && set.has(i) ? MARK : MISS)).join('')}`);
      }
      while (cells.length % 7) cells.push('');
      const grid = [];
      for (let i = 0; i < cells.length; i += 7) grid.push(cells.slice(i, i + 7));
      const strip = i => { let s = ''; for (let d = 1; d <= len; d++) { const dt = L.utcDate(y, m0, d); if (dt > today) break; const set = days.get(L.formatDate(dt)); s += (set && set.has(i) ? MARK : MISS) + (((d + lead) % 7 === 0) ? ' ' : ''); } return s.trim() || '(no days yet)'; };
      const width = Math.max(...habits.map(h => h.length));
      return {
        items,
        bars: stats.map(s => ({ label: s.name, value: lastCounted ? Math.round(s.inMonth / lastCounted * 100) : 0, max: 100, display: lastCounted ? `${Math.round(s.inMonth / lastCounted * 100)}% of days so far` : 'month not started' })),
        table: { caption: `${monthName}: marks in habit order (${habits.map((h, i) => `${i + 1} ${h}`).join(', ')}); ${MARK} done, ${MISS} missed`, columns: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'], rows: grid },
        text: `${monthName}, one mark per day, a gap between weeks\n` + habits.map((h, i) => `${h.padEnd(width)}  ${strip(i)}`).join('\n') + '\n',
        note: 'Your habits and log are saved in this browser only. A streak stays alive until today ends, so it shows yesterday\u2019s streak until you log today.'
      };
    }
  };
  return { meta, spec, streaks, parseLog };
});
