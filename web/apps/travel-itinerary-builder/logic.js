(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'travel-itinerary-builder', name: 'Travel Itinerary Builder', tagline: 'Day-by-day plan to print',
    features: ['Each day gets its real date and weekday from the start date', 'Activities sorted by time within each day; untimed ones come after', 'Days with nothing planned are shown as free days',
      'Warns when two plans share the same time on the same day', 'Plain-text plan to copy, download or print, plus a table for spreadsheets'] };

  const MAX_DAYS = 60, MAX_ROWS = 300;
  const SHORT_DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  function blank(x) { return x === undefined || x === null || String(x).trim() === ''; }
  const hhmm = m => String(Math.floor(m / 60)).padStart(2, '0') + ':' + String(m % 60).padStart(2, '0');
  const shortDate = d => `${SHORT_DAYS[d.getUTCDay()]} ${d.getUTCDate()} ${L.MONTHS[d.getUTCMonth()].slice(0, 3)} ${d.getUTCFullYear()}`;

  /** "7:05", "07:05", "7 am", "7:30pm", "12 noon" -> minutes after midnight. Blank -> null. */
  function parseTime(s, label) {
    const t = String(s === undefined || s === null ? '' : s).trim().toLowerCase().replace(/\./g, '');
    if (!t) return null;
    if (t === 'noon' || t === '12 noon') return 720;
    const m = /^(\d{1,2})(?::(\d{2}))?\s*(am|pm)?$/.exec(t);
    if (!m || (!m[2] && !m[3])) L.fail(`${label}: enter a time like 07:30, 7:30 pm or 9 am.`);
    let h = Number(m[1]);
    const mi = m[2] ? Number(m[2]) : 0;
    if (mi > 59) L.fail(`${label}: minutes must be 00 to 59.`);
    if (m[3]) {
      if (h < 1 || h > 12) L.fail(`${label}: with am/pm the hour must be 1 to 12.`);
      h = (h % 12) + (m[3] === 'pm' ? 12 : 0);
    } else if (h > 23) L.fail(`${label}: hours must be 00 to 23.`);
    return h * 60 + mi;
  }

  /** Days of the trip with their sorted plans. */
  function build(start, days, rows) {
    const out = [];
    for (let d = 1; d <= days; d++) out.push({ day: d, date: L.addDays(start, d - 1), plans: [] });
    rows.forEach((r, i) => out[r.day - 1].plans.push(Object.assign({ order: i }, r)));
    for (const d of out) {
      d.plans.sort((a, b) => (a.time === null) - (b.time === null) || (a.time || 0) - (b.time || 0) || a.order - b.order);
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'title', label: 'Trip name', type: 'text', value: 'Hunza family trip' },
      { id: 'start', label: 'First day of the trip', type: 'date', value: '2027-04-09' },
      { id: 'days', label: 'Number of days', type: 'number', value: '4' },
      { id: 'plans', label: 'Plans', type: 'rows', rowName: 'plan', columns: [
        { id: 'day', label: 'Day no.', type: 'number', value: '1' }, { id: 'time', label: 'Time (optional)', placeholder: '07:30' },
        { id: 'what', label: 'What', placeholder: 'Leave for Naran' }, { id: 'where', label: 'Where / notes', placeholder: 'Booking ref, address' }],
        value: [
          { day: '1', time: '06:00', what: 'Leave Islamabad by road', where: 'Fill fuel at Hazara Motorway' },
          { day: '1', time: '13:00', what: 'Lunch stop', where: 'Besham' },
          { day: '1', time: '', what: 'Check in, Gilgit hotel', where: 'Booking ref GLT-2291' },
          { day: '2', time: '09:00', what: 'Drive to Karimabad', where: '' },
          { day: '2', time: '15:00', what: 'Baltit Fort tour', where: 'Tickets at the gate' },
          { day: '4', time: '07:00', what: 'Drive back to Islamabad', where: '' }] }
    ],
    compute(v) {
      const title = String(v.title || '').trim() || 'My trip';
      if (title.length > 120) L.fail('Keep the trip name under 120 characters.');
      const start = L.parseDate(v.start, 'first day of the trip', { minYear: 1900, maxYear: 2200 });
      const days = L.num(v.days, 'Number of days', { integer: true, min: 1, max: MAX_DAYS });
      const raw = (v.plans || []).filter(r => !blank(r.time) || !blank(r.what) || !blank(r.where));
      if (raw.length > MAX_ROWS) L.fail(`Use at most ${MAX_ROWS} plans.`);
      const rows = raw.map((r, i) => {
        const n = i + 1;
        const day = L.num(r.day, `the day number on plan ${n}`, { integer: true, min: 1 });
        if (day > days) L.fail(`Plan ${n} is on day ${day}, but the trip has only ${days} day${days === 1 ? '' : 's'}. Raise the number of days or fix the day.`);
        const what = String(r.what || '').trim();
        if (!what) L.fail(`Plan ${n}: write what you will do.`);
        return { day, time: parseTime(r.time, `Plan ${n} time`), what, where: String(r.where || '').trim() };
      });
      const plan = build(start, days, rows);
      const end = L.addDays(start, days - 1);
      const clashes = [];
      for (const d of plan) {
        const seen = new Map();
        for (const p of d.plans) if (p.time !== null) {
          if (seen.has(p.time)) clashes.push(`Day ${d.day} at ${hhmm(p.time)}: "${seen.get(p.time)}" and "${p.what}"`);
          else seen.set(p.time, p.what);
        }
      }
      const free = plan.filter(d => !d.plans.length).map(d => d.day);
      const lines = [title, `${shortDate(start)} to ${shortDate(end)} (${days} day${days === 1 ? '' : 's'}, ${days - 1} night${days - 1 === 1 ? '' : 's'})`, ''];
      for (const d of plan) {
        lines.push(`Day ${d.day} · ${L.longDate(d.date)}`);
        if (!d.plans.length) lines.push('  Free day: nothing planned yet');
        for (const p of d.plans) lines.push(`  ${p.time === null ? 'Any time' : hhmm(p.time) + '   '}  ${p.what}${p.where ? ' (' + p.where + ')' : ''}`);
        lines.push('');
      }
      const table = { caption: 'Plan as a table', columns: ['Day', 'Date', 'Time', 'What', 'Where / notes'], rows: [] };
      for (const d of plan) {
        if (!d.plans.length) table.rows.push([d.day, L.formatDate(d.date), '', 'Free day', '']);
        for (const p of d.plans) table.rows.push([d.day, L.formatDate(d.date), p.time === null ? 'Any time' : hhmm(p.time), p.what, p.where]);
      }
      return {
        items: [
          { label: 'Dates', value: `${shortDate(start)} to ${shortDate(end)}` },
          { label: 'Length', value: `${days} day${days === 1 ? '' : 's'}, ${days - 1} night${days - 1 === 1 ? '' : 's'}` },
          { label: 'Plans', value: `${rows.length} across ${days - free.length} day${days - free.length === 1 ? '' : 's'}` },
          { label: 'Free days', value: free.length ? free.map(d => 'Day ' + d).join(', ') : 'none' },
          { label: 'Time clashes', value: clashes.length ? clashes.join('; ') : 'none' }
        ],
        text: lines.join('\n').trimEnd() + '\n',
        filename: 'itinerary.txt',
        table,
        note: 'Times are local times at the place you are on that day. Use Print for a paper copy, or Download to keep the plan on your phone.'
      };
    }
  };
  return { meta, spec, parseTime, build };
});
