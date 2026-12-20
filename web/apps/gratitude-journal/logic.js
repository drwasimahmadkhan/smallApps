(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'gratitude-journal',
    name: 'Gratitude Journal',
    tagline: 'Three good things a day with history',
    features: ['One row a day with up to three good things, saved in this browser',
      'Today\'s progress (how many of three), your streak of days in a row and how many full days of three',
      'What you wrote a week ago today, to look back on',
      'The words that come up most often across your history',
      'Your whole history newest first; copy or download it as text']
  };
  const SHORT_DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const STOP = new Set('the and for with was were that this from have had has are but not you your our all got after about into then them they their there what when which while very just been more some than too out its it\'s his her she him who off over also only went made make really today'.split(' '));
  const str = x => String(x === undefined || x === null ? '' : x).trim();

  function readDays(rows, today) {
    const seen = new Map();
    return rows.map((r, i) => {
      const ds = str(r.date);
      const things = [r.one, r.two, r.three].map(str).filter(Boolean);
      if (!things.length) return null; // a day not written yet (today's row is added with only its date)
      if (!ds) L.fail(`Row ${i + 1}: choose the date.`);
      const d = L.parseDate(ds, `the date on row ${i + 1}`, { minYear: 1900, maxYear: 2200 });
      if (L.daysBetween(today, d) > 0) L.fail(`Row ${i + 1}: ${ds} is after today.`);
      if (seen.has(ds)) L.fail(`Row ${i + 1}: ${ds} is already on row ${seen.get(ds)}. Keep one row per day.`);
      seen.set(ds, i + 1);
      if (things.some(t => t.length > 200)) L.fail(`Row ${i + 1}: keep each good thing under 200 characters.`);
      return { ds, d, things };
    }).filter(Boolean).sort((a, b) => b.d - a.d);
  }

  /** Days in a row with at least one good thing, ending today (or yesterday while today is still empty). */
  function streak(days, today) {
    const has = new Set(days.map(x => x.ds));
    let cur = has.has(L.formatDate(today)) ? today : L.addDays(today, -1), n = 0;
    while (has.has(L.formatDate(cur))) { n++; cur = L.addDays(cur, -1); }
    return n;
  }

  function topWords(days, k) {
    const counts = new Map();
    for (const x of days) for (const t of x.things) {
      for (const w of new Set(t.toLowerCase().match(/[\p{L}']{3,}/gu) || [])) if (!STOP.has(w)) counts.set(w, (counts.get(w) || 0) + 1);
    }
    return [...counts].filter(([, n]) => n > 1).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, k);
  }

  const spec = {
    inputs: [
      { id: 'days', label: 'Good things, one row per day', type: 'rows', rowName: 'day', columns: [
        { id: 'date', label: 'Date', type: 'date' },
        { id: 'one', label: 'Good thing 1', placeholder: 'Ammi\'s biryani' },
        { id: 'two', label: 'Good thing 2', placeholder: 'Finished the report' },
        { id: 'three', label: 'Good thing 3', placeholder: 'A walk in the park' }],
        value: () => [{ date: L.todayISO(), one: '', two: '', three: '' }] },
      { id: 'search', label: 'Search your history (optional)', type: 'text', value: '' },
      { id: 'today', label: 'Today (leave blank to use this device\'s date)', type: 'date', value: '' }
    ],
    compute(v) {
      const today = L.parseDate(str(v.today) || L.todayISO(), 'Today', { minYear: 1900, maxYear: 2200 });
      const rows = Array.isArray(v.days) ? v.days : [];
      if (rows.length > 3700) L.fail('Keep the journal under 3,700 days (about ten years).');
      const days = readDays(rows, today);
      const tds = L.formatDate(today);
      const todayRow = days.find(x => x.ds === tds);
      const n = todayRow ? todayRow.things.length : 0;
      const weekAgo = days.find(x => x.ds === L.formatDate(L.addDays(today, -7)));
      const full = days.filter(x => x.things.length === 3).length;
      const total = L.sum(days.map(x => x.things.length));
      const run = streak(days, today);
      const items = [
        { label: 'Today', value: n === 3 ? '3 of 3 written. Well done!' : `${n} of 3 written`, highlight: n < 3 },
        { label: 'Streak', value: `${run} day${run === 1 ? '' : 's'} in a row` },
        { label: 'History', value: days.length ? `${total} good things on ${days.length} day${days.length === 1 ? '' : 's'} (${full} full day${full === 1 ? '' : 's'} of three)` : 'Nothing yet: write today\'s three' },
        { label: 'A week ago today', value: weekAgo ? weekAgo.things.join('; ') : 'Nothing written that day' }
      ];
      const tw = topWords(days, 5);
      if (tw.length) items.push({ label: 'Comes up most', value: tw.map(([w, c]) => `${w} (${c} days)`).join(', ') });
      const terms = str(v.search).toLowerCase().split(/\s+/).filter(Boolean);
      const shown = days.filter(x => terms.every(t => x.things.join(' ').toLowerCase().includes(t)));
      if (terms.length) items.push({ label: 'Days matching the search', value: `${shown.length} of ${days.length}` });
      const fmtDay = x => `${SHORT_DAYS[x.d.getUTCDay()]} ${x.ds}`;
      return Object.assign({ items,
        text: shown.length ? shown.map(x => `${fmtDay(x)}\n` + x.things.map((t, i) => `  ${i + 1}. ${t}`).join('\n')).join('\n\n') : 'Nothing to show yet.',
        filename: 'gratitude-journal.txt',
        note: 'Kept in this browser only (not uploaded, not encrypted). Add a new row each day; Reset clears everything, so download your history now and then.' },
      shown.length ? { table: { caption: 'History, newest first', columns: ['Day', '1', '2', '3'], rows: shown.map(x => [fmtDay(x), x.things[0] || '', x.things[1] || '', x.things[2] || '']) } } : {});
    }
  };
  return { meta, spec, readDays, streak, topWords };
});
