(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'flight-time-calculator', name: 'Flight Time Calculator', tagline: 'Duration across time zones',
    features: ['Real flight time from local departure and arrival times in two different time zones',
      'Or the local arrival time from the departure time and the flight length', 'Daylight saving applied for the date (London, Toronto, New York, Sydney...)',
      'Time difference, both times in UTC, the time back home when you land and date changes across the date line'] };

  const ZONES = [
    ['Asia/Karachi', 'Pakistan (Karachi, Lahore, Islamabad)'], ['Asia/Dubai', 'UAE (Dubai, Abu Dhabi, Sharjah)'], ['Asia/Riyadh', 'Saudi Arabia (Jeddah, Riyadh, Madinah)'],
    ['Asia/Qatar', 'Qatar (Doha)'], ['Asia/Muscat', 'Oman (Muscat)'], ['Asia/Bahrain', 'Bahrain'], ['Asia/Kuwait', 'Kuwait'], ['Europe/Istanbul', 'Turkey (Istanbul)'],
    ['Asia/Baku', 'Azerbaijan (Baku)'], ['Asia/Tehran', 'Iran (Tehran)'], ['Asia/Kabul', 'Afghanistan (Kabul)'], ['Asia/Tashkent', 'Uzbekistan (Tashkent)'],
    ['Asia/Kolkata', 'India (Delhi, Mumbai)'], ['Asia/Kathmandu', 'Nepal (Kathmandu)'], ['Asia/Colombo', 'Sri Lanka (Colombo)'], ['Asia/Dhaka', 'Bangladesh (Dhaka)'],
    ['Asia/Bangkok', 'Thailand (Bangkok)'], ['Asia/Kuala_Lumpur', 'Malaysia (Kuala Lumpur)'], ['Asia/Singapore', 'Singapore'], ['Asia/Shanghai', 'China (Beijing, Shanghai, Urumqi flights)'],
    ['Asia/Hong_Kong', 'Hong Kong'], ['Asia/Seoul', 'South Korea (Seoul)'], ['Asia/Tokyo', 'Japan (Tokyo)'], ['Australia/Perth', 'Australia West (Perth)'],
    ['Australia/Sydney', 'Australia East (Sydney, Melbourne)'], ['Pacific/Auckland', 'New Zealand (Auckland)'], ['Africa/Cairo', 'Egypt (Cairo)'],
    ['Africa/Nairobi', 'Kenya (Nairobi)'], ['Africa/Johannesburg', 'South Africa (Johannesburg)'], ['Europe/Moscow', 'Russia (Moscow)'], ['Europe/Athens', 'Greece (Athens)'],
    ['Europe/Berlin', 'Central Europe (Paris, Berlin, Rome, Madrid, Oslo)'], ['Europe/London', 'UK (London, Manchester, Birmingham)'], ['Europe/Dublin', 'Ireland (Dublin)'],
    ['America/New_York', 'US East (New York, Washington)'], ['America/Toronto', 'Canada East (Toronto, Montreal)'], ['America/Chicago', 'US Central (Chicago, Houston)'],
    ['America/Denver', 'US Mountain (Denver)'], ['America/Edmonton', 'Canada Mountain (Calgary, Edmonton)'], ['America/Los_Angeles', 'US West (Los Angeles, San Francisco)'],
    ['America/Vancouver', 'Canada West (Vancouver)'], ['UTC', 'UTC (GMT, no daylight saving)']];
  const ZONE = new Map(ZONES);
  const MIN = 60000;

  const fmts = new Map();
  /** Local wall-clock parts of instant ms in zone tz. */
  function parts(ms, tz) {
    if (!fmts.has(tz)) fmts.set(tz, new Intl.DateTimeFormat('en-GB', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }));
    const p = {};
    for (const x of fmts.get(tz).formatToParts(new Date(ms))) p[x.type] = x.value;
    return { date: `${p.year}-${p.month}-${p.day}`, time: `${p.hour}:${p.minute}`, wall: Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute) };
  }
  /** Minutes the zone is ahead of UTC at instant ms. */
  const offset = (ms, tz) => Math.round((parts(ms, tz).wall - Math.floor(ms / MIN) * MIN) / MIN);

  /** UTC instant of a local date and time in tz; refuses a time skipped by daylight saving and notes a repeated one. */
  function toInstant(iso, hm, tz, label) {
    const d = L.parseDate(iso, `${label} date`, { minYear: 1970, maxYear: 2100 });
    const m = /^(\d{1,2}):(\d{2})$/.exec(String(hm || '').trim());
    if (!m) L.fail(`${L.sentence(label)} time: enter a 24-hour time like 09:05 or 21:40.`);
    const h = L.num(m[1], `${label} hour`, { integer: true, min: 0, max: 23 }), mi = L.num(m[2], `${label} minutes`, { integer: true, min: 0, max: 59 });
    const wall = d.getTime() + (h * 60 + mi) * MIN;
    const cands = [...new Set([offset(wall - 14 * 3600000, tz), offset(wall + 14 * 3600000, tz), offset(wall, tz)])]
      .map(o => wall - o * MIN).filter(t => parts(t, tz).wall === wall).sort((a, b) => a - b);
    if (!cands.length) L.fail(`${String(hm).trim()} on ${iso} does not exist in ${ZONE.get(tz)}: the clocks jump forward that night. Check the time on your ticket.`);
    return { ms: cands[0], twice: cands.length > 1 };
  }

  const hmText = mins => `${Math.floor(mins / 60)} h ${String(mins % 60).padStart(2, '0')} min`;
  const utcText = ms => new Date(ms).toISOString().slice(0, 16).replace('T', ' ') + ' UTC';
  function diffText(mins) {
    if (mins === 0) return 'Same time in both places';
    const a = Math.abs(mins);
    const text = [Math.floor(a / 60) ? Math.floor(a / 60) + ' h' : '', a % 60 ? (a % 60) + ' min' : ''].filter(Boolean).join(' ');
    return `Destination is ${text} ${mins > 0 ? 'ahead' : 'behind'}`;
  }
  function dayShift(fromIso, toIso) {
    const n = L.daysBetween(L.parseDate(fromIso), L.parseDate(toIso));
    return n === 0 ? 'same day' : n > 0 ? `+${n} day${n === 1 ? '' : 's'}` : `${n} day${n === -1 ? '' : 's'} (earlier date)`;
  }

  const spec = {
    inputs: [
      { id: 'from', label: 'Departing from', type: 'select', value: 'Asia/Karachi', options: ZONES.map(([value, label]) => ({ value, label })) },
      { id: 'depDate', label: 'Departure date (local)', type: 'date', value: '2026-12-20' },
      { id: 'depTime', label: 'Departure time (local, 24-hour)', type: 'text', value: '10:00', placeholder: '10:00' },
      { id: 'to', label: 'Arriving at', type: 'select', value: 'Europe/London', options: ZONES.map(([value, label]) => ({ value, label })) },
      { id: 'mode', label: 'I know the', type: 'select', value: 'arrival', options: [{ value: 'arrival', label: 'Arrival time: work out the flight length' }, { value: 'duration', label: 'Flight length: work out the arrival time' }] },
      { id: 'arrDate', label: 'Arrival date (local)', type: 'date', value: '2026-12-20' },
      { id: 'arrTime', label: 'Arrival time (local, 24-hour)', type: 'text', value: '14:45', placeholder: '14:45' },
      { id: 'duration', label: 'Flight length (h:mm)', type: 'text', value: '9:45', placeholder: '9:45', help: 'Used only when you choose "Flight length" above.' }
    ],
    compute(v) {
      const from = v.from, to = v.to;
      if (!ZONE.has(from)) L.fail('Choose a valid departure city.');
      if (!ZONE.has(to)) L.fail('Choose a valid arrival city.');
      const mode = v.mode || 'arrival';
      L.choice({ arrival: 1, duration: 1 }, mode, 'option for what you know');
      const dep = toInstant(v.depDate, v.depTime, from, 'departure');
      let arrMs, twice = dep.twice;
      if (mode === 'arrival') {
        const arr = toInstant(v.arrDate, v.arrTime, to, 'arrival');
        arrMs = arr.ms; twice = twice || arr.twice;
        if (arrMs <= dep.ms) L.fail('The arrival is not after the departure once time zones are counted. Check both dates (overnight flights land the next day) and the cities.');
      } else {
        const m = /^(\d{1,2}):(\d{2})$/.exec(String(v.duration || '').trim());
        if (!m) L.fail('Flight length: enter hours and minutes like 9:45.');
        const mins = L.num(m[1], 'flight length hours', { integer: true, min: 0, max: 99 }) * 60 + L.num(m[2], 'flight length minutes', { integer: true, min: 0, max: 59 });
        if (mins <= 0) L.fail('The flight length must be more than zero.');
        arrMs = dep.ms + mins * MIN;
      }
      const mins = Math.round((arrMs - dep.ms) / MIN);
      if (mins > 72 * 60) L.fail('That is more than 72 hours: check the dates.');
      const depL = parts(dep.ms, from), arrL = parts(arrMs, to), homeAtArr = parts(arrMs, from);
      const diff = offset(dep.ms, to) - offset(dep.ms, from);
      const notes = [];
      if (twice) notes.push('One of the local times happens twice that night because the clocks go back; the earlier one is used.');
      if (offset(arrMs, from) !== offset(dep.ms, from) || offset(arrMs, to) !== offset(dep.ms, to)) notes.push('Daylight saving changes during the trip; it is counted.');
      if (arrL.wall < depL.wall) notes.push('Because of the time difference you land at an earlier local clock time than you took off.');
      if (mins > 20 * 60) notes.push('Over 20 hours: this probably includes a stop or a connection.');
      return {
        items: [
          { label: 'Flight time', value: hmText(mins) },
          { label: 'Arrives (local time)', value: `${arrL.date} ${arrL.time} (${dayShift(depL.date, arrL.date)})` },
          { label: 'Time difference', value: diffText(diff) },
          { label: 'Time back home when you land', value: `${homeAtArr.date} ${homeAtArr.time}` },
          { label: 'Departure / arrival in UTC', value: `${utcText(dep.ms)} / ${utcText(arrMs)}` }
        ],
        table: { caption: 'Both clocks', columns: ['', ZONE.get(from), ZONE.get(to)],
          rows: [['Departure', `${depL.date} ${depL.time}`, `${parts(dep.ms, to).date} ${parts(dep.ms, to).time}`], ['Arrival', `${homeAtArr.date} ${homeAtArr.time}`, `${arrL.date} ${arrL.time}`]] },
        note: notes.concat(['Times use each city\'s official time zone rules for that date, built into your browser.']).join(' ')
      };
    }
  };
  return { meta, spec, toInstant, offset };
});
