(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'world-clock',
    name: 'World Clock',
    tagline: 'Current time in several cities',
    features: ['Live time in the cities you choose, ticking every second while the page is open',
      'Daylight saving handled by your browser\'s own time-zone data (London, New York, Sydney...)',
      'Hours ahead or behind your home city, including half-hour zones (India, Iran, Nepal)',
      'Day, date and whether it is night there, so you know if it is a good time to call',
      'Name each clock (for example "Bhai in Dubai"); your list is saved in this browser']
  };

  const ZONES = [
    ['Asia/Karachi', 'Pakistan (Karachi, Lahore, Islamabad)'], ['Asia/Dubai', 'UAE (Dubai, Abu Dhabi)'], ['Asia/Riyadh', 'Saudi Arabia (Riyadh, Jeddah, Makkah)'],
    ['Asia/Qatar', 'Qatar (Doha)'], ['Asia/Kuwait', 'Kuwait'], ['Asia/Muscat', 'Oman (Muscat)'], ['Asia/Bahrain', 'Bahrain'], ['Asia/Tehran', 'Iran (Tehran)'],
    ['Asia/Kabul', 'Afghanistan (Kabul)'], ['Asia/Kolkata', 'India (Delhi, Mumbai)'], ['Asia/Kathmandu', 'Nepal (Kathmandu)'], ['Asia/Dhaka', 'Bangladesh (Dhaka)'],
    ['Asia/Bangkok', 'Thailand (Bangkok)'], ['Asia/Kuala_Lumpur', 'Malaysia (Kuala Lumpur)'], ['Asia/Singapore', 'Singapore'], ['Asia/Shanghai', 'China (Beijing, Shanghai)'],
    ['Asia/Hong_Kong', 'Hong Kong'], ['Asia/Tokyo', 'Japan (Tokyo)'], ['Asia/Seoul', 'South Korea (Seoul)'], ['Australia/Perth', 'Australia West (Perth)'],
    ['Australia/Adelaide', 'Australia South (Adelaide)'], ['Australia/Sydney', 'Australia East (Sydney, Melbourne)'], ['Pacific/Auckland', 'New Zealand (Auckland)'],
    ['Europe/Istanbul', 'Turkey (Istanbul)'], ['Europe/Moscow', 'Russia (Moscow)'], ['Africa/Cairo', 'Egypt (Cairo)'], ['Africa/Nairobi', 'Kenya (Nairobi)'],
    ['Africa/Johannesburg', 'South Africa (Johannesburg)'], ['Africa/Lagos', 'Nigeria (Lagos)'], ['Europe/Berlin', 'Central Europe (Berlin, Paris, Rome)'],
    ['Europe/London', 'UK (London, Manchester)'], ['Europe/Dublin', 'Ireland (Dublin)'], ['America/Sao_Paulo', 'Brazil (Sao Paulo)'], ['America/St_Johns', 'Canada (Newfoundland)'],
    ['America/Toronto', 'Canada East (Toronto)'], ['America/New_York', 'US East (New York)'], ['America/Chicago', 'US Central (Chicago, Houston)'],
    ['America/Denver', 'US Mountain (Denver)'], ['America/Los_Angeles', 'US West (Los Angeles, Seattle)'], ['America/Vancouver', 'Canada West (Vancouver)'], ['UTC', 'UTC / GMT']];
  const ZONE_NAME = {};
  for (const [z, n] of ZONES) ZONE_NAME[z] = n;
  const OPTIONS = ZONES.map(([value, label]) => ({ value, label }));
  const SHORT_DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const SHORT_MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const two = n => String(n).padStart(2, '0');
  const fmts = new Map();

  /** Wall clock of instant ms in zone tz: { y, m (1-12), d, h, mi, s }. */
  function wall(ms, tz) {
    if (!fmts.has(tz)) fmts.set(tz, new Intl.DateTimeFormat('en-GB', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' }));
    const p = {};
    for (const x of fmts.get(tz).formatToParts(new Date(ms))) p[x.type] = Number(x.value);
    return { y: p.year, m: p.month, d: p.day, h: p.hour % 24, mi: p.minute, s: p.second };
  }
  /** Minutes zone tz is ahead of UTC at instant ms. */
  function offset(ms, tz) {
    const w = wall(ms, tz);
    const asUtc = L.utcDate(w.y, w.m - 1, w.d).getTime() + ((w.h * 60 + w.mi) * 60 + w.s) * 1000;
    return Math.round((asUtc - Math.floor(ms / 1000) * 1000) / 60000);
  }
  function diffText(min) {
    if (min === 0) return 'same time';
    const a = Math.abs(min), h = Math.floor(a / 60), m = a % 60;
    return `${h ? h + ' h' : ''}${h && m ? ' ' : ''}${m ? m + ' min' : ''} ${min > 0 ? 'ahead' : 'behind'}`;
  }
  function timeText(w, h12, secs) {
    const tail = secs ? `:${two(w.s)}` : '';
    if (!h12) return `${two(w.h)}:${two(w.mi)}${tail}`;
    return `${w.h % 12 || 12}:${two(w.mi)}${tail} ${w.h < 12 ? 'am' : 'pm'}`;
  }
  function phase(h) {
    if (h >= 22 || h < 6) return 'Night';
    if (h < 9) return 'Early morning';
    if (h < 17) return 'Daytime (9 to 5)';
    return 'Evening';
  }

  const clock = { now: () => Date.now() };
  let tick = null;
  function scheduleTick() {
    if (typeof window === 'undefined' || !window.SmallRuntime || typeof setTimeout !== 'function') return;
    clearTimeout(tick);
    tick = setTimeout(() => window.SmallRuntime.run(), 1000 - (Date.now() % 1000) + 20);
  }

  const spec = {
    inputs: [
      { id: 'home', label: 'My home city', type: 'select', value: 'Asia/Karachi', options: OPTIONS },
      { id: 'clocks', label: 'Clocks', type: 'rows', rowName: 'city', columns: [
        { id: 'zone', label: 'City', type: 'select', value: 'Asia/Dubai', options: OPTIONS },
        { id: 'name', label: 'Your name for it (optional)', placeholder: 'Bhai in Dubai' }],
        value: [{ zone: 'Asia/Dubai', name: '' }, { zone: 'Asia/Riyadh', name: '' }, { zone: 'Europe/London', name: '' }, { zone: 'America/New_York', name: '' }] },
      { id: 'format', label: 'Clock', type: 'select', value: '24', options: [{ value: '24', label: '24-hour (15:30)' }, { value: '12', label: '12-hour (3:30 pm)' }] },
      { id: 'seconds', label: 'Show seconds', type: 'checkbox', value: true }
    ],
    compute(v) {
      L.choice(ZONE_NAME, v.home, 'home city');
      const h12 = L.choice({ 12: true, 24: false }, String(v.format), 'clock format');
      const rows = Array.isArray(v.clocks) ? v.clocks : [];
      if (rows.length > 40) L.fail('Keep the list to 40 clocks or fewer.');
      const list = rows.map((r, i) => {
        const z = String(r.zone || '').trim();
        const name = String(r.name === undefined || r.name === null ? '' : r.name).trim();
        if (!z && !name) return null;
        L.choice(ZONE_NAME, z, `city on row ${i + 1}`);
        if (name.length > 40) L.fail(`Row ${i + 1}: keep the name under 40 characters.`);
        return { z, name };
      }).filter(Boolean);
      const now = clock.now();
      if (!Number.isFinite(now)) L.fail('This device\'s clock could not be read.');
      const homeW = wall(now, v.home), homeOff = offset(now, v.home);
      const homeDay = L.utcDate(homeW.y, homeW.m - 1, homeW.d);
      const dateText = w => { const dt = L.utcDate(w.y, w.m - 1, w.d); return `${SHORT_DAYS[dt.getUTCDay()]} ${w.d} ${SHORT_MONTHS[w.m - 1]}`; };
      const table = { caption: `Times now (home: ${ZONE_NAME[v.home]})`, columns: ['Clock', 'Time', 'Day', 'From home', 'There it is'], rows: [] };
      for (const c of list) {
        const w = wall(now, c.z), off = offset(now, c.z);
        const shift = L.daysBetween(homeDay, L.utcDate(w.y, w.m - 1, w.d));
        table.rows.push([c.name ? `${c.name} (${ZONE_NAME[c.z]})` : ZONE_NAME[c.z], timeText(w, h12, v.seconds), dateText(w) + (shift > 0 ? ' (tomorrow)' : shift < 0 ? ' (yesterday)' : ''), diffText(off - homeOff), phase(w.h)]);
      }
      scheduleTick();
      const items = [{ label: `Home: ${ZONE_NAME[v.home]}`, value: `${timeText(homeW, h12, v.seconds)}, ${dateText(homeW)}`, highlight: true }];
      table.rows.slice(0, 4).forEach(r => items.push({ label: r[0], value: `${r[1]}, ${r[2]} · ${r[3]}` }));
      if (!list.length) items.push({ label: 'Clocks', value: 'Press "+ Add city" to add a clock' });
      const off = homeOff;
      items.push({ label: 'Home offset from UTC', value: `UTC${off < 0 ? '−' : '+'}${two(Math.floor(Math.abs(off) / 60))}:${two(Math.abs(off) % 60)}` });
      return Object.assign({ items }, list.length ? { table } : {}, { note: 'Times come from this device\'s clock and its built-in time-zone rules, so they are only as right as the device\'s own clock. Your list is saved in this browser.' });
    }
  };
  return { meta, spec, wall, offset, diffText, clock, ZONES };
});
