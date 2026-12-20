(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'time-zone-converter', name: 'Time Zone Converter', tagline: 'Convert a time across zones',
    features: ['Daylight saving applied for the exact date (UK, Europe, US, Canada, Australia, New Zealand)', 'Half-hour and 45-minute zones (India, Iran, Afghanistan, Nepal, Adelaide)',
      'Shows when the date changes (next day / day before)', 'Warns about times skipped or repeated when clocks change', 'Same moment in 40 places, sorted by offset'] };

  const ZONES = [
    ['Asia/Karachi', 'Pakistan (Karachi, Lahore, Islamabad)'], ['UTC', 'UTC / GMT'], ['Asia/Dubai', 'UAE (Dubai, Abu Dhabi)'], ['Asia/Riyadh', 'Saudi Arabia (Riyadh, Jeddah, Makkah)'],
    ['Asia/Qatar', 'Qatar (Doha)'], ['Asia/Kuwait', 'Kuwait'], ['Asia/Muscat', 'Oman (Muscat)'], ['Asia/Bahrain', 'Bahrain'], ['Asia/Tehran', 'Iran (Tehran)'], ['Asia/Kabul', 'Afghanistan (Kabul)'],
    ['Asia/Kolkata', 'India (Delhi, Mumbai)'], ['Asia/Kathmandu', 'Nepal (Kathmandu)'], ['Asia/Dhaka', 'Bangladesh (Dhaka)'], ['Asia/Bangkok', 'Thailand (Bangkok)'],
    ['Asia/Kuala_Lumpur', 'Malaysia (Kuala Lumpur)'], ['Asia/Singapore', 'Singapore'], ['Asia/Shanghai', 'China (Beijing, Shanghai)'], ['Asia/Hong_Kong', 'Hong Kong'],
    ['Asia/Tokyo', 'Japan (Tokyo)'], ['Asia/Seoul', 'South Korea (Seoul)'], ['Australia/Perth', 'Australia West (Perth)'], ['Australia/Adelaide', 'Australia South (Adelaide)'],
    ['Australia/Sydney', 'Australia East (Sydney, Melbourne)'], ['Pacific/Auckland', 'New Zealand (Auckland)'], ['Europe/Istanbul', 'Turkey (Istanbul)'], ['Europe/Moscow', 'Russia (Moscow)'],
    ['Africa/Cairo', 'Egypt (Cairo)'], ['Africa/Nairobi', 'Kenya (Nairobi)'], ['Africa/Johannesburg', 'South Africa (Johannesburg)'], ['Africa/Lagos', 'Nigeria (Lagos)'],
    ['Europe/Berlin', 'Central Europe (Berlin, Paris, Rome)'], ['Europe/London', 'UK (London, Manchester)'], ['Europe/Dublin', 'Ireland (Dublin)'], ['America/Sao_Paulo', 'Brazil (Sao Paulo)'],
    ['America/St_Johns', 'Canada (Newfoundland)'], ['America/Toronto', 'Canada East (Toronto)'], ['America/New_York', 'US East (New York)'], ['America/Chicago', 'US Central (Chicago, Houston)'],
    ['America/Denver', 'US Mountain (Denver)'], ['America/Los_Angeles', 'US West (Los Angeles, Seattle)'], ['America/Vancouver', 'Canada West (Vancouver)']];
  const ZONE_NAME = new Map(ZONES);
  const fmts = new Map();

  /** Wall clock of instant ms in zone tz: { y, m, d, h, mi } (m 1-12). */
  function wall(ms, tz) {
    if (!fmts.has(tz)) fmts.set(tz, new Intl.DateTimeFormat('en-GB', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }));
    const p = {};
    for (const x of fmts.get(tz).formatToParts(new Date(ms))) p[x.type] = Number(x.value);
    return { y: p.year, m: p.month, d: p.day, h: p.hour, mi: p.minute };
  }
  const asUtc = w => L.utcDate(w.y, w.m - 1, w.d).getTime() + (w.h * 60 + w.mi) * 60000;
  /** Minutes zone tz is ahead of UTC at instant ms. */
  const offset = (ms, tz) => Math.round((asUtc(wall(ms, tz)) - Math.floor(ms / 60000) * 60000) / 60000);

  /**
   * The instant when the clocks in tz show `w`. kind: 'ok', 'repeated' (clocks went back, the earlier
   * of the two is used) or 'skipped' (clocks jumped forward; read with the offset in force just before).
   */
  function toInstant(w, tz) {
    const base = asUtc(w);
    const before = offset(base - 86400000, tz), after = offset(base + 86400000, tz);
    const cands = [...new Set([base - before * 60000, base - after * 60000])].filter(t => asUtc(wall(t, tz)) === base).sort((a, b) => a - b);
    if (cands.length === 2) return { ms: cands[0], kind: 'repeated' };
    if (cands.length === 1) return { ms: cands[0], kind: 'ok' };
    return { ms: base - before * 60000, kind: 'skipped' };
  }

  function parseTime(s) {
    const t = String(s === undefined || s === null ? '' : s).trim().toLowerCase().replace(/\./g, '');
    const m = /^(\d{1,2})(?::(\d{2}))?\s*(am|pm)?$/.exec(t);
    if (!m || (!m[2] && !m[3])) L.fail('Enter the time like 14:30, 2:30 pm or 9 am.');
    let h = Number(m[1]);
    const mi = m[2] ? Number(m[2]) : 0;
    if (mi > 59) L.fail('Minutes must be 00 to 59.');
    if (m[3]) { if (h < 1 || h > 12) L.fail('With am/pm the hour must be 1 to 12.'); h = (h % 12) + (m[3] === 'pm' ? 12 : 0); }
    else if (h > 23) L.fail('Hours must be 00 to 23 (use 00:00 for midnight).');
    return { h, mi };
  }

  const two = n => String(n).padStart(2, '0');
  const utcText = o => 'UTC' + (o < 0 ? '−' : '+') + two(Math.floor(Math.abs(o) / 60)) + ':' + two(Math.abs(o) % 60);
  const dayShift = (w, ref) => { const d = L.daysBetween(L.utcDate(ref.y, ref.m - 1, ref.d), L.utcDate(w.y, w.m - 1, w.d)); return d > 0 ? ' (next day)' : d < 0 ? ' (day before)' : ''; };
  const span = m => [Math.floor(m / 60) ? Math.floor(m / 60) + ' h' : '', m % 60 ? m % 60 + ' min' : ''].filter(Boolean).join(' ');
  const show = w => `${two(w.h)}:${two(w.mi)}, ${L.longDate(L.utcDate(w.y, w.m - 1, w.d))}`;

  const spec = {
    inputs: [
      { id: 'date', label: 'Date', type: 'date', value: '2027-01-20' },
      { id: 'time', label: 'Time', type: 'text', value: '09:00', placeholder: '14:30 or 2:30 pm' },
      { id: 'from', label: 'In', type: 'select', value: 'Asia/Karachi', options: ZONES.map(([v, l]) => ({ value: v, label: l })) },
      { id: 'to', label: 'Convert to', type: 'select', value: 'Europe/London', options: ZONES.map(([v, l]) => ({ value: v, label: l })) }
    ],
    compute(v) {
      if (!ZONE_NAME.has(v.from)) L.fail('Choose the time zone to convert from in the list.');
      if (!ZONE_NAME.has(v.to)) L.fail('Choose the time zone to convert to in the list.');
      const d = L.parseDate(v.date, 'date', { minYear: 1970, maxYear: 2100 });
      const t = parseTime(v.time);
      const src = { y: d.getUTCFullYear(), m: d.getUTCMonth() + 1, d: d.getUTCDate(), h: t.h, mi: t.mi };
      const inst = toInstant(src, v.from);
      const fromW = wall(inst.ms, v.from), toW = wall(inst.ms, v.to);
      const fo = offset(inst.ms, v.from), to = offset(inst.ms, v.to);
      const diff = to - fo;
      const items = [
        { label: ZONE_NAME.get(v.to), value: show(toW) + dayShift(toW, src), highlight: true },
        { label: ZONE_NAME.get(v.from), value: show(fromW) },
        { label: 'Difference', value: diff === 0 ? 'same time' : `${ZONE_NAME.get(v.to).split(' (')[0]} is ${span(Math.abs(diff))} ${diff > 0 ? 'ahead' : 'behind'}` },
        { label: 'UTC', value: show(wall(inst.ms, 'UTC')) + ` (offsets: ${utcText(fo)} → ${utcText(to)})` }
      ];
      if (inst.kind === 'skipped') items.push({ label: 'Clock change', value: `${two(src.h)}:${two(src.mi)} does not exist in ${ZONE_NAME.get(v.from)} on ${L.formatDate(d)}: clocks jump forward. Read as ${two(fromW.h)}:${two(fromW.mi)}.` });
      if (inst.kind === 'repeated') items.push({ label: 'Clock change', value: `${two(src.h)}:${two(src.mi)} happens twice in ${ZONE_NAME.get(v.from)} on ${L.formatDate(d)} (clocks go back); the first one (${utcText(fo)}) is used.` });
      const rows = ZONES.map(([z, name]) => ({ name, w: wall(inst.ms, z), o: offset(inst.ms, z) })).sort((a, b) => a.o - b.o || a.name.localeCompare(b.name));
      return {
        items,
        table: { caption: 'The same moment around the world', columns: ['Place', 'Time', 'Date', 'Offset'],
          rows: rows.map(r => [r.name, `${two(r.w.h)}:${two(r.w.mi)}`, L.formatDate(L.utcDate(r.w.y, r.w.m - 1, r.w.d)) + dayShift(r.w, src), utcText(r.o)]) },
        note: 'Uses your browser\u2019s time zone rules, so daylight saving dates follow the official calendars it knows.'
      };
    }
  };
  return { meta, spec, toInstant, offset, wall, parseTime };
});
