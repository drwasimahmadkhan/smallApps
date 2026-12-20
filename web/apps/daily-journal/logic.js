(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'daily-journal',
    name: 'Daily Journal',
    tagline: 'Private daily entries stored locally',
    features: ['Write each day under a line with its date (2026-12-17); anything after the date on that line is the day\'s title',
      'Kept only in this browser and never uploaded; the entries are saved as you type',
      'Your writing streak, longest streak, entries this month and words written',
      'Search all entries, or pick a date to copy just that day',
      'Download the whole journal, in date order, as a text file for safekeeping']
  };
  const MAX_CHARS = 1000000;
  const HEAD = /^\s*(\d{4}-\d{1,2}-\d{1,2})(?:\s+(.*))?$/;
  const SHORT_DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const str = x => String(x === undefined || x === null ? '' : x);
  const countWords = s => (str(s).match(/\S+/g) || []).length;

  /** Entries from the journal text: { ds, d, title, body, words }, one per date (a date written twice is merged). */
  function parseJournal(text, today) {
    const byDay = new Map();
    let cur = null;
    str(text).replace(/\r\n?/g, '\n').split('\n').forEach((line, i) => {
      const m = HEAD.exec(line);
      if (m && /^\d{4}-\d{2}-\d{2}$/.test(m[1])) {
        const d = L.parseDate(m[1], `the date on line ${i + 1}`, { minYear: 1900, maxYear: 2200 });
        if (L.daysBetween(today, d) > 0) L.fail(`Line ${i + 1}: ${m[1]} is after today.`);
        const ds = m[1];
        if (!byDay.has(ds)) byDay.set(ds, { ds, d, title: '', lines: [], merged: false });
        else byDay.get(ds).merged = true;
        cur = byDay.get(ds);
        if (m[2] && m[2].trim() && !cur.title) cur.title = m[2].trim().slice(0, 80);
        else if (m[2] && m[2].trim()) cur.lines.push(m[2].trim());
        return;
      }
      if (m && !m[2]) L.fail(`Line ${i + 1}: write the date as YYYY-MM-DD, like 2026-01-05.`);
      if (!cur) { if (line.trim()) L.fail(`Line ${i + 1}: start the journal with a date line like ${L.formatDate(today)}.`); return; }
      cur.lines.push(line);
    });
    return [...byDay.values()].map(e => {
      const body = e.lines.join('\n').trim();
      return { ds: e.ds, d: e.d, title: e.title, body, words: countWords(body), merged: e.merged };
    }).sort((a, b) => a.d - b.d);
  }

  /** Current streak (ending today, or yesterday if today is not written yet) and the longest run of days. */
  function streaks(entries, today) {
    const has = new Set(entries.filter(e => e.words > 0).map(e => e.ds));
    let cur = has.has(L.formatDate(today)) ? today : L.addDays(today, -1), current = 0;
    while (has.has(L.formatDate(cur))) { current++; cur = L.addDays(cur, -1); }
    let longest = 0, run = 0, prev = null;
    for (const e of entries.filter(x => x.words > 0)) {
      run = prev && L.daysBetween(prev, e.d) === 1 ? run + 1 : 1;
      longest = Math.max(longest, run);
      prev = e.d;
    }
    return { current, longest };
  }

  const spec = {
    inputs: [
      { id: 'journal', label: 'Journal (start each day with its date on its own line)', type: 'textarea', rows: 16, wide: true, spellcheck: true, value: () => L.todayISO() + '\n' },
      { id: 'search', label: 'Search entries (optional)', type: 'text', value: '' },
      { id: 'day', label: 'Show one day to copy (optional)', type: 'date', value: '' },
      { id: 'today', label: 'Today (leave blank to use this device\'s date)', type: 'date', value: '' }
    ],
    compute(v) {
      const text = str(v.journal);
      if (text.length > MAX_CHARS) L.fail('The journal is over 1,000,000 characters: download it and start a new one, so the browser can keep saving it.');
      const today = L.parseDate(str(v.today).trim() || L.todayISO(), 'Today', { minYear: 1900, maxYear: 2200 });
      const entries = parseJournal(text, today);
      const note = 'Private to this browser: nothing is uploaded, but it is not encrypted, so anyone who uses this browser profile can read it. Clearing site data or Reset deletes it; download a copy now and then.';
      const written = entries.filter(e => e.words > 0);
      const st = streaks(entries, today);
      const thisMonth = written.filter(e => e.d.getUTCFullYear() === today.getUTCFullYear() && e.d.getUTCMonth() === today.getUTCMonth()).length;
      const total = L.sum(written.map(e => e.words));
      const todayEntry = entries.find(e => e.ds === L.formatDate(today));
      const items = [
        { label: 'Today', value: todayEntry && todayEntry.words ? `Written: ${todayEntry.words} word${todayEntry.words === 1 ? '' : 's'}` : 'Not written yet', highlight: !(todayEntry && todayEntry.words) },
        { label: 'Writing streak', value: `${st.current} day${st.current === 1 ? '' : 's'} (longest ${st.longest})` },
        { label: `Entries in ${L.MONTHS[today.getUTCMonth()]}`, value: `${thisMonth} of ${today.getUTCDate()} days so far` },
        { label: 'All entries', value: written.length ? `${written.length} days, ${L.fmt(total, 0)} words (about ${L.fmt(total / written.length, 0)} a day)` : 'None yet' }
      ];
      const merged = entries.filter(e => e.merged).map(e => e.ds);
      if (merged.length) items.push({ label: 'Dates written twice (joined)', value: merged.join(', ') });
      const terms = str(v.search).toLowerCase().split(/\s+/).filter(Boolean);
      const shown = written.filter(e => terms.every(t => (e.title + '\n' + e.body).toLowerCase().includes(t))).reverse();
      if (terms.length) items.push({ label: 'Entries matching the search', value: `${shown.length} of ${written.length}` });
      const dayRaw = str(v.day).trim();
      let out = written.map(e => `${e.ds}${e.title ? ' ' + e.title : ''}\n${e.body}`).join('\n\n');
      let filename = 'journal.txt';
      if (dayRaw) {
        const d = L.parseDate(dayRaw, 'the day to show', { minYear: 1900, maxYear: 2200 });
        const e = entries.find(x => x.ds === L.formatDate(d));
        out = e ? `${e.ds}${e.title ? ' ' + e.title : ''}\n${e.body}` : `No entry for ${L.formatDate(d)}.`;
        filename = `journal-${L.formatDate(d)}.txt`;
      }
      return Object.assign({ items, text: out || 'Nothing written yet.', filename, note },
        shown.length ? { table: { caption: 'Entries, newest first', columns: ['Date', 'Day', 'Words', 'Begins'], rows: shown.map(e => [e.ds, SHORT_DAYS[e.d.getUTCDay()], e.words, (e.title || e.body.replace(/\s+/g, ' ')).slice(0, 60)]) } } : {});
    }
  };
  return { meta, spec, parseJournal, streaks };
});
