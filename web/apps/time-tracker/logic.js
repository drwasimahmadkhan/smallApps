(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'time-tracker', name: 'Time Tracker', tagline: 'Track time per project and export CSV',
    features: ['Log each block of work with a start and end time (or just a duration)', 'Totals per project in hours:minutes and decimal hours, with share of the total',
      'Optional hourly rate per project for billing, and rounding up to 6 or 15 minutes', 'Filter by date range, warns about overlapping entries, and downloads the log as CSV'] };

  const str = x => String(x === undefined || x === null ? '' : x).trim();
  const MAX_ROWS = 2000;
  const ROUND = { none: 0, '6': 6, '15': 15 };

  /** "9:05", "17:30", "5:30 pm" -> minutes after midnight. */
  function parseClock(s, label) {
    const t = str(s).toLowerCase().replace(/\./g, '');
    let m = /^(\d{1,2})(?::(\d{2}))?\s*(am|pm)$/.exec(t);
    if (m) {
      const h = Number(m[1]), mi = Number(m[2] || 0);
      if (h < 1 || h > 12 || mi > 59) L.fail(`${label}: "${s}" is not a real time.`);
      return (h % 12 + (m[3] === 'pm' ? 12 : 0)) * 60 + mi;
    }
    m = /^(\d{1,2}):(\d{2})$/.exec(t);
    if (!m) L.fail(`${label}: enter a time like 09:00, 17:30 or 5:30 pm.`);
    const h = L.num(m[1], label, { integer: true, min: 0, max: 23 }), mi = L.num(m[2], label, { integer: true, min: 0, max: 59 });
    return h * 60 + mi;
  }

  /** "1:30" (hours:minutes) or "1.5" (hours) -> whole minutes. */
  function parseDuration(s, label) {
    const t = str(s);
    const m = /^(\d{1,2}):(\d{2})$/.exec(t);
    let mins;
    if (m) {
      if (Number(m[2]) > 59) L.fail(`${label}: minutes must be 59 or less, like 1:45.`);
      mins = Number(m[1]) * 60 + Number(m[2]);
    } else mins = Math.round(L.num(t, label, { min: 0 }) * 60);
    if (mins <= 0) L.fail(`${label} must be more than zero.`);
    if (mins > 24 * 60) L.fail(`${label} is more than 24 hours: split it into one entry per day.`);
    return mins;
  }

  /** Text cells that start like a formula get a leading ' so spreadsheets show them as text. */
  const safeCell = s => (/^[=+\-@]/.test(s) ? "'" + s : s);
  const hm = mins => `${Math.floor(mins / 60)}:${String(Math.round(mins % 60)).padStart(2, '0')}`;
  const clock = mins => hm(mins % 1440).padStart(5, '0');

  function readEntries(rows) {
    if (rows.length > MAX_ROWS) L.fail(`Keep the log to ${MAX_ROWS} entries or fewer.`);
    const out = [];
    rows.forEach((r, i) => {
      if (['date', 'project', 'start', 'end', 'duration', 'note'].every(k => !str(r[k]))) return;
      const lab = `Row ${i + 1}`;
      const date = L.parseDate(r.date, `${lab} date`, { minYear: 1990, maxYear: 2100 });
      const project = str(r.project);
      if (!project) L.fail(`${lab}: type the project name.`);
      if (project.length > 80) L.fail(`${lab}: keep the project name under 80 characters.`);
      let start = null, end = null, mins, overnight = false;
      if (str(r.start) || str(r.end)) {
        if (!str(r.start) || !str(r.end)) L.fail(`${lab}: give both a start and an end time, or leave both blank and type a duration.`);
        if (str(r.duration)) L.fail(`${lab}: give either start and end times or a duration, not both.`);
        start = parseClock(r.start, `${lab} start`);
        end = parseClock(r.end, `${lab} end`);
        if (end === start) L.fail(`${lab}: the end time is the same as the start time.`);
        if (end < start) { end += 1440; overnight = true; }
        mins = end - start;
      } else {
        if (!str(r.duration)) L.fail(`${lab}: give a start and end time, or a duration like 1:30.`);
        mins = parseDuration(r.duration, `${lab} duration`);
      }
      out.push({ row: i + 1, iso: L.formatDate(date), date, project, start, end, mins, overnight, note: str(r.note) });
    });
    return out;
  }

  function readRates(text) {
    const rates = new Map();
    L.lines(text).forEach((raw, i) => {
      const line = raw.trim();
      if (!line) return;
      const m = /^(.+?)\s*[=:]\s*([^=:]+)$/.exec(line);
      if (!m) L.fail(`Hourly rates line ${i + 1}: write it as Project = rate, like Website = 2500.`);
      rates.set(m[1].trim().toLowerCase(), { name: m[1].trim(), rate: L.num(m[2], `the hourly rate for ${m[1].trim()}`, { min: 0, max: 1e7 }) });
    });
    return rates;
  }

  /** Pairs of entries on the same date whose times overlap. */
  function overlaps(entries) {
    const timed = entries.filter(e => e.start !== null).map(e => ({ e, a: e.date.getTime() / 60000 + e.start, b: e.date.getTime() / 60000 + e.end }))
      .sort((x, y) => x.a - y.a);
    const out = [];
    for (let i = 0; i < timed.length; i++) {
      for (let j = i + 1; j < timed.length && timed[j].a < timed[i].b; j++) out.push([timed[i].e.row, timed[j].e.row]);
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'log', label: 'Time log', type: 'rows', rowName: 'entry', wide: true, columns: [
        { id: 'date', label: 'Date', type: 'date' },
        { id: 'project', label: 'Project', placeholder: 'Website' },
        { id: 'start', label: 'Start', placeholder: '09:00' },
        { id: 'end', label: 'End', placeholder: '12:30' },
        { id: 'duration', label: 'Or duration (h:mm)', placeholder: '1:30' },
        { id: 'note', label: 'Note', placeholder: 'What you did' }],
        value: [
          { date: '2026-12-14', project: 'Website redesign', start: '09:00', end: '12:30', duration: '', note: 'Home page layout' },
          { date: '2026-12-14', project: 'Client calls', start: '14:00', end: '14:45', duration: '', note: 'Weekly check-in' },
          { date: '2026-12-15', project: 'Website redesign', start: '10:15', end: '13:00', duration: '', note: 'Contact form' },
          { date: '2026-12-16', project: 'Accounts', start: '', end: '', duration: '1:30', note: 'Invoices' }] },
      { id: 'rates', label: 'Hourly rates, optional (one per line: Project = rate)', type: 'textarea', rows: 3, value: 'Website redesign = 2500\nClient calls = 2000' },
      { id: 'round', label: 'Round each entry up to', type: 'select', value: 'none',
        options: [{ value: 'none', label: 'No rounding (exact minutes)' }, { value: '6', label: '6 minutes (0.1 hour)' }, { value: '15', label: '15 minutes' }] },
      { id: 'from', label: 'Only from date (optional)', type: 'date', value: '' },
      { id: 'to', label: 'Only to date (optional)', type: 'date', value: '' }
    ],
    compute(v) {
      const step = L.choice(ROUND, v.round === undefined || v.round === '' ? 'none' : v.round, 'rounding');
      const all = readEntries(Array.isArray(v.log) ? v.log : []);
      const from = str(v.from) ? L.parseDate(v.from, 'the from date') : null;
      const to = str(v.to) ? L.parseDate(v.to, 'the to date') : null;
      if (from && to && to < from) L.fail('The "to" date must be on or after the "from" date.');
      const entries = all.filter(e => (!from || e.date >= from) && (!to || e.date <= to));
      if (!all.length) L.fail('Add at least one entry with a date, project and time.');
      if (!entries.length) L.fail('No entries fall between those dates.');
      entries.forEach(e => { e.billed = step ? Math.ceil(e.mins / step) * step : e.mins; });
      const rates = readRates(v.rates);
      const projects = [];
      for (const e of entries) {
        let p = projects.find(x => x.key === e.project.toLowerCase());
        if (!p) { p = { key: e.project.toLowerCase(), name: e.project, n: 0, mins: 0 }; projects.push(p); }
        p.n++; p.mins += e.billed;
      }
      projects.sort((a, b) => b.mins - a.mins);
      const total = L.sum(projects.map(p => p.mins));
      const rateOf = name => rates.get(name.toLowerCase());
      const amount = p => (rateOf(p.name) ? Math.round(p.mins / 60 * rateOf(p.name).rate * 100) / 100 : null);
      const billable = projects.filter(p => amount(p) !== null);
      const totalAmount = L.sum(billable.map(amount));
      const notes = [];
      const ov = overlaps(entries);
      if (ov.length) notes.push('Overlapping entries (time counted twice): ' + ov.slice(0, 5).map(([a, b]) => `rows ${a} and ${b}`).join(', ') + (ov.length > 5 ? ` and ${ov.length - 5} more` : '') + '.');
      const unused = [...rates.values()].filter(r => !projects.some(p => p.key === r.name.toLowerCase()));
      if (unused.length) notes.push('No entries match the rate for: ' + unused.map(r => r.name).join(', ') + '. Check the spelling.');
      if (entries.some(e => e.overnight)) notes.push('An end time earlier than the start is read as the next morning (past midnight).');
      if (step) notes.push(`Each entry is rounded up to the next ${step} minutes before adding.`);
      const csvRows = entries.slice().sort((a, b) => a.date - b.date || (a.start === null ? 1e9 : a.start) - (b.start === null ? 1e9 : b.start) || a.row - b.row).map(e => {
        const r = rateOf(e.project);
        return [e.iso, safeCell(e.project), e.start === null ? '' : clock(e.start), e.end === null ? '' : clock(e.end), String(e.billed), (e.billed / 60).toFixed(2), r ? (Math.round(e.billed / 60 * r.rate * 100) / 100).toFixed(2) : '', safeCell(e.note)];
      });
      return {
        items: [
          { label: 'Total time', value: `${hm(total)} (${L.fmt(total / 60, 2)} hours)` },
          { label: 'Entries', value: `${entries.length}${entries.length < all.length ? ` of ${all.length} (date filter on)` : ''}` },
          { label: 'Billable amount', value: billable.length ? L.fmt(totalAmount, 2) + (billable.length < projects.length ? ' (some projects have no rate)' : '') : 'No rates given' },
          ...projects.slice(0, 6).map(p => ({ label: p.name, value: `${hm(p.mins)} (${L.fmt(p.mins / total * 100, 1)}%)` }))
        ],
        bars: projects.map(p => ({ label: p.name, value: p.mins / 60, display: hm(p.mins) })),
        table: { caption: 'Time per project', columns: ['Project', 'Entries', 'Time (h:mm)', 'Hours', 'Share', 'Amount'],
          rows: projects.map(p => [p.name, String(p.n), hm(p.mins), L.fmt(p.mins / 60, 2), L.fmt(p.mins / total * 100, 1) + '%', amount(p) === null ? '—' : L.fmt(amount(p), 2)]) },
        text: L.toCSV(['Date', 'Project', 'Start', 'End', 'Minutes', 'Hours', 'Amount', 'Note'], csvRows),
        filename: 'time-log.csv', mime: 'text/csv',
        note: notes.join(' ') || 'Your log is kept in this browser only. Use Download for the full log as CSV (opens in Excel or Google Sheets).'
      };
    }
  };
  return { meta, spec, parseClock, parseDuration, readEntries, overlaps };
});
