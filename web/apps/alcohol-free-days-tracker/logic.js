(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'alcohol-free-days-tracker',
    name: 'Alcohol-free Days Tracker',
    tagline: 'Count healthy streak days',
    features: ['List only the days you drank (and how many drinks, if you like); every other day counts as alcohol-free', 'Current streak, longest streak and the share of alcohol-free days',
      'Week by week (Monday to Sunday) against your goal of alcohol-free days', 'Total and average drinks when you log them', 'Kept in this browser only']
  };

  const blank = x => String(x === undefined || x === null ? '' : x).trim() === '';

  /** "2026-12-05" or "2026-12-05 3" per line -> Map(date string -> drinks or null). */
  function readDays(text, start, today) {
    const map = new Map();
    L.lines(text).forEach((raw, i) => {
      const line = raw.trim();
      if (!line || line.startsWith('#')) return;
      // The date, then an optional drink count after a space, tab or comma ("2026-12-05, 3").
      const m = /^([^\s,]*)(?:\s*[,\t]\s*|\s+)?(.*)$/.exec(line);
      const dt = L.parseDate(m[1], `the date on line ${i + 1}`, { minYear: 1900, maxYear: 2200 });
      if (dt < start) L.fail(`Line ${i + 1} (${m[1]}) is before the day you started tracking (${L.formatDate(start)}).`);
      if (dt > today) L.fail(`Line ${i + 1} (${m[1]}) is after today (${L.formatDate(today)}).`);
      const drinks = m[2].trim() === '' ? null : L.num(m[2].trim(), `the drinks on line ${i + 1}`, { min: 0, max: 100 });
      const key = L.formatDate(dt);
      if (drinks === 0) L.fail(`Line ${i + 1}: a day with 0 drinks is alcohol-free; just leave it out.`);
      if (map.has(key)) L.fail(`${key} is listed twice; put that day's total drinks on one line.`);
      map.set(key, drinks);
    });
    return map;
  }

  /** Streaks over the days start..today, where drank(dateString) says if that day had alcohol. */
  function streaks(start, today, drank) {
    let longest = 0, longestEnd = null, run = 0;
    for (let d = start; d <= today; d = L.addDays(d, 1)) {
      if (drank.has(L.formatDate(d))) run = 0;
      else { run++; if (run > longest) { longest = run; longestEnd = d; } }
    }
    return { current: run, longest, longestEnd };
  }

  function defaultStart() { return L.formatDate(L.addDays(L.parseDate(L.todayISO()), -27)); }
  function defaultDays() {
    const t = L.parseDate(L.todayISO());
    return [26, 24, 20, 19, 13, 6].map((n, i) => `${L.formatDate(L.addDays(t, -n))} ${[2, 1, 3, 2, 1, 2][i]}`).join('\n');
  }

  const spec = {
    inputs: [
      { id: 'start', label: 'Started tracking on', type: 'date', value: defaultStart },
      { id: 'today', label: 'Today', type: 'date', value: () => L.todayISO() },
      { id: 'days', label: 'Days you drank (one date per line, drinks optional)', type: 'textarea', rows: 6, value: defaultDays, help: 'Like 2026-12-05 or 2026-12-05 3. Every day not listed is alcohol-free.' },
      { id: 'goal', label: 'Goal: alcohol-free days per week', type: 'number', value: '5' }
    ],
    compute(v) {
      const start = L.parseDate(v.start, 'the start date', { minYear: 1900, maxYear: 2200 });
      const today = L.parseDate(v.today, 'today\'s date', { minYear: 1900, maxYear: 2200 });
      if (today < start) L.fail('Today must be on or after the start date.');
      const total = L.daysBetween(start, today) + 1;
      if (total > 3660) L.fail('Track at most 10 years at a time; choose a later start date.');
      const goal = L.num(v.goal, 'Goal', { integer: true, min: 0, max: 7 });
      const drank = readDays(v.days, start, today);
      const s = streaks(start, today, drank);
      const free = total - drank.size;
      const counted = [...drank.values()].filter(x => x !== null);
      const weeks = [];
      // Weeks run Monday to Sunday; the first and last may be partial.
      let w = L.addDays(start, -((start.getUTCDay() + 6) % 7));
      for (; w <= today; w = L.addDays(w, 7)) {
        let days = 0, af = 0, drinks = 0, known = true;
        for (let k = 0; k < 7; k++) {
          const d = L.addDays(w, k);
          if (d < start || d > today) continue;
          days++;
          const key = L.formatDate(d);
          if (drank.has(key)) { const x = drank.get(key); if (x === null) known = false; else drinks += x; } else af++;
        }
        const full = days === 7;
        // Only the current week can still reach the goal (its days after today are still to come).
        const ahead = L.daysBetween(today, L.addDays(w, 6));
        const met = af >= goal ? 'Yes' : full ? 'No' : ahead > 0 && af + ahead >= goal ? 'Still possible' : w < start ? 'Part week' : 'No';
        weeks.push({ w, days, af, drinks, known, row: [L.formatDate(w), `${days} day${days === 1 ? '' : 's'}${full ? '' : ' (part week)'}`, af, days - af, counted.length ? (known ? L.fmtSmart(drinks) : `${L.fmtSmart(drinks)}+`) : '—', met] });
      }
      const fullWeeks = weeks.filter(x => x.days === 7);
      const metWeeks = fullWeeks.filter(x => x.af >= goal).length;
      const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
      return {
        items: [
          { label: 'Current alcohol-free streak', value: s.current ? `${plural(s.current, 'day')} (counting today)` : 'Starts again tomorrow', highlight: true },
          { label: 'Longest streak', value: s.longest ? `${plural(s.longest, 'day')}, ending ${L.longDate(s.longestEnd)}` : '—' },
          { label: 'Alcohol-free days', value: `${free} of ${total} (${L.fmtSmart(L.round(free / total * 100, 1))}%)` },
          { label: `Full weeks with at least ${goal} alcohol-free day${goal === 1 ? '' : 's'}`, value: fullWeeks.length ? `${metWeeks} of ${fullWeeks.length}` : 'No full week yet' },
          { label: 'Drinks logged', value: counted.length ? `${L.fmtSmart(L.sum(counted))} on ${plural(counted.length, 'day')} (average ${L.fmt(L.sum(counted) / counted.length, 1)} a drinking day)` + (counted.length < drank.size ? `; ${drank.size - counted.length} day(s) without a count` : '') : 'No counts given' }
        ],
        bars: weeks.slice(-12).map(x => ({ label: 'Wk ' + L.formatDate(x.w).slice(5), value: x.af, max: 7, display: `${x.af}/${x.days} free` })),
        table: { caption: 'Week by week (Monday to Sunday)', columns: ['Week of', 'Tracked', 'Alcohol-free', 'Drinking days', 'Drinks', 'Goal met'], rows: weeks.map(x => x.row) },
        note: 'Health services generally advise several alcohol-free days each week. If cutting down is hard, or you get shaky, sweaty or anxious when you stop, talk to a doctor: stopping suddenly after heavy daily drinking can be dangerous.'
      };
    }
  };
  return { meta, spec, readDays, streaks };
});
