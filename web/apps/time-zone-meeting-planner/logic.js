(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'time-zone-meeting-planner', name: 'Time Zone Meeting Planner', tagline: 'Find overlapping working hours across zones',
    features: ['Each person or office with its own time zone and working hours', 'Daylight saving is applied for the date you pick (London, New York, Sydney...)',
      'Lists every window when everyone is free, or the best slot when no time suits all', 'Hour-by-hour grid with each person\'s local time'] };

  const ZONES = [
    ['Asia/Karachi', 'Pakistan (Karachi, Lahore)'], ['Asia/Dubai', 'UAE (Dubai)'], ['Asia/Riyadh', 'Saudi Arabia (Riyadh)'], ['Asia/Qatar', 'Qatar (Doha)'],
    ['Asia/Kabul', 'Afghanistan (Kabul)'], ['Asia/Tehran', 'Iran (Tehran)'], ['Asia/Kolkata', 'India (Delhi, Mumbai)'], ['Asia/Kathmandu', 'Nepal'], ['Asia/Dhaka', 'Bangladesh (Dhaka)'],
    ['Asia/Kuala_Lumpur', 'Malaysia (Kuala Lumpur)'], ['Asia/Singapore', 'Singapore'], ['Asia/Shanghai', 'China (Beijing, Shanghai)'], ['Asia/Tokyo', 'Japan (Tokyo)'],
    ['Australia/Sydney', 'Australia (Sydney)'], ['Pacific/Auckland', 'New Zealand (Auckland)'], ['Europe/Istanbul', 'Turkey (Istanbul)'], ['Africa/Nairobi', 'Kenya (Nairobi)'],
    ['Africa/Lagos', 'Nigeria (Lagos)'], ['Europe/Berlin', 'Germany, France, Italy (Berlin)'], ['Europe/London', 'UK (London)'], ['UTC', 'UTC'],
    ['America/Toronto', 'Canada East (Toronto)'], ['America/New_York', 'US East (New York)'], ['America/Chicago', 'US Central (Chicago)'], ['America/Denver', 'US Mountain (Denver)'],
    ['America/Los_Angeles', 'US West (Los Angeles)']];
  const ZONE_NAME = new Map(ZONES);
  const STEP = 15 * 60000;

  const fmts = new Map();
  /** Local date (YYYY-MM-DD) and minutes after midnight of instant `ms` in zone `tz`. */
  const memo = new Map();
  function local(ms, tz) {
    const k = tz + '@' + ms;
    if (memo.has(k)) return memo.get(k);
    if (memo.size > 50000) memo.clear();
    const r = localUncached(ms, tz);
    memo.set(k, r);
    return r;
  }
  function localUncached(ms, tz) {
    if (!fmts.has(tz)) fmts.set(tz, new Intl.DateTimeFormat('en-GB', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }));
    const p = {};
    for (const x of fmts.get(tz).formatToParts(new Date(ms))) p[x.type] = x.value;
    return { date: `${p.year}-${p.month}-${p.day}`, min: Number(p.hour) * 60 + Number(p.minute) };
  }
  const hhmm = m => String(Math.floor(m / 60)).padStart(2, '0') + ':' + String(m % 60).padStart(2, '0');

  function parseTime(s, label) {
    const m = /^(\d{1,2}):(\d{2})$/.exec(String(s || '').trim());
    if (!m) L.fail(`${label}: enter a 24-hour time like 09:00 or 17:30.`);
    const h = L.num(m[1], label, { integer: true, min: 0, max: 24 }), mi = L.num(m[2], label, { integer: true, min: 0, max: 59 });
    if (h === 24 && mi > 0) L.fail(`${label}: the latest time is 24:00.`);
    return h * 60 + mi;
  }

  /** Is minute-of-day `m` inside working hours (end exclusive; end before start means a night shift)? */
  function working(m, p) { return p.start < p.end ? m >= p.start && m < p.end : m >= p.start || m < p.end; }
  function freeFor(ms, p, len) {
    for (let t = ms; t < ms + len * 60000; t += STEP) if (!working(local(t, p.zone).min, p)) return false;
    return true;
  }

  /** Instants (every 15 minutes) that fall on `iso` in the first person's zone. */
  function daySlots(iso, tz) {
    const base = Date.parse(iso + 'T00:00:00Z');
    const out = [];
    for (let t = base - 15 * 3600000; t < base + 39 * 3600000; t += STEP) if (local(t, tz).date === iso) out.push(t);
    return out;
  }

  /**
   * Shared windows: runs of 15-minute slots of the chosen day (first person's zone) when everyone is working.
   * Meeting starts: slots where a meeting of `len` minutes starts and ends inside everyone's hours (it may run past midnight).
   */
  function plan(people, iso, len) {
    const ref = people[0].zone;
    const slots = daySlots(iso, ref);
    const all = slots.map(t => people.every(p => working(local(t, p.zone).min, p)));
    const windows = [];
    for (let i = 0; i < slots.length; i++) {
      if (!all[i] || (i > 0 && all[i - 1])) continue;
      let j = i; while (j + 1 < slots.length && all[j + 1]) j++;
      windows.push({ from: slots[i], to: slots[j] + STEP });
    }
    const fits = slots.map(t => people.map(p => freeFor(t, p, len)));
    const startIdx = fits.findIndex(f => f.every(Boolean));
    let best = null;
    if (startIdx < 0) fits.forEach((f, i) => { const n = f.filter(Boolean).length; if (!best || n > best.n) best = { n, t: slots[i], who: people.filter((p, k) => f[k]).map(p => p.name) }; });
    return { slots, windows, first: startIdx >= 0 ? slots[startIdx] : null, best };
  }

  function at(ms, p, iso) {
    const l = local(ms, p.zone);
    const shift = L.daysBetween(L.parseDate(iso), L.parseDate(l.date));
    return hhmm(l.min) + (shift > 0 ? ' (next day)' : shift < 0 ? ' (day before)' : '');
  }

  const spec = {
    inputs: [
      { id: 'people', label: 'People or offices', type: 'rows', rowName: 'person', columns: [
        { id: 'name', label: 'Name', placeholder: 'Lahore office' },
        { id: 'zone', label: 'Time zone', type: 'select', options: ZONES.map(([v, l]) => ({ value: v, label: l })) },
        { id: 'start', label: 'Work starts', placeholder: '09:00' }, { id: 'end', label: 'Work ends', placeholder: '17:00' }],
        value: [{ name: 'Lahore', zone: 'Asia/Karachi', start: '09:00', end: '17:00' }, { name: 'London', zone: 'Europe/London', start: '09:00', end: '17:30' },
          { name: 'Dubai', zone: 'Asia/Dubai', start: '09:00', end: '18:00' }] },
      { id: 'date', label: 'Meeting date (blank = today; sets daylight saving)', type: 'date', value: '' },
      { id: 'len', label: 'Meeting length (minutes)', type: 'number', value: '60' }
    ],
    compute(v) {
      const rows = (v.people || []).filter(r => String(r.name || '').trim() || String(r.start || '').trim() || String(r.end || '').trim());
      if (rows.length < 2) L.fail('Add at least two people or offices.');
      if (rows.length > 12) L.fail('Use at most 12 people or offices.');
      const people = rows.map((r, i) => {
        const name = String(r.name || '').trim() || `Person ${i + 1}`;
        const zone = r.zone || ZONES[0][0];
        if (!ZONE_NAME.has(zone)) L.fail(`${name}: choose a time zone from the list.`);
        const start = parseTime(r.start, `${name} start`), end = parseTime(r.end, `${name} end`);
        if (start === end || (start === 0 && end === 0)) L.fail(`${name}: start and end are the same time (use 00:00 to 24:00 for all day).`);
        return { name, zone, start, end: end === 1440 ? 0 : end, label: `${hhmm(start)}–${hhmm(end)}` };
      });
      const len = L.num(v.len, 'Meeting length', { integer: true, min: 15, max: 720 });
      if (len % 15) L.fail('Meeting length must be a multiple of 15 minutes.');
      const iso = L.formatDate(L.parseDate(String(v.date || '').trim() || L.todayISO(), 'Meeting date'));
      const r = plan(people, iso, len);
      const ref = people[0];
      const items = [];
      const total = L.sum(r.windows.map(w => (w.to - w.from) / 60000));
      items.push({ label: 'Everyone working', value: r.windows.length ? r.windows.map(w => `${at(w.from, ref, iso)}–${at(w.to, ref, iso)}`).join(', ') + ` (${ref.name} time)` : 'never at the same time on ' + iso });
      items.push({ label: 'Shared time', value: `${Math.floor(total / 60)} h ${total % 60} min` });
      if (r.first !== null) {
        items.push({ label: `Earliest ${len}-minute meeting`, value: people.map(p => `${p.name} ${at(r.first, p, iso)}`).join(' · ') });
      } else {
        items.push({ label: `Earliest ${len}-minute meeting`, value: 'No slot suits everyone' });
        items.push({ label: 'Best you can do', value: r.best.n ? `${r.best.n} of ${people.length} (${r.best.who.join(', ')}): ` + people.map(p => `${p.name} ${at(r.best.t, p, iso)}`).join(' · ') : 'nobody is working at the same time' });
      }
      items.push({ label: 'Working hours', value: people.map(p => `${p.name} ${p.label} (${ZONE_NAME.get(p.zone)})`).join('; ') });
      const hours = r.slots.filter(t => local(t, ref.zone).min % 60 === 0);
      return {
        items,
        table: { caption: `Hour by hour on ${iso} (✓ = working)`, columns: people.map(p => p.name).concat(['Free']),
          rows: hours.map(t => { const f = people.map(p => working(local(t, p.zone).min, p)); return people.map((p, k) => at(t, p, iso) + (f[k] ? ' ✓' : '')).concat([`${f.filter(Boolean).length}/${people.length}`]); }) },
        note: 'Times in the first column and the windows above are in ' + ref.name + ' time. A meeting fits when it starts and ends inside everyone\'s working hours.'
      };
    }
  };
  return { meta, spec, plan, local, parseTime, ZONES };
});
