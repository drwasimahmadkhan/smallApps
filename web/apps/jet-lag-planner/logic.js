(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'jet-lag-planner', name: 'Jet Lag Planner', tagline: 'Sleep shift plan before travel',
    features: ['Time difference worked out for your travel date, daylight saving included', 'Bedtime and wake-up time for each night before you fly',
      'Earlier nights for eastward trips, later nights for westward ones', 'When to seek and avoid bright light', 'How many days the rest of the change is likely to take after arrival'] };

  const ZONES = [
    ['Asia/Karachi', 'Pakistan (Karachi, Lahore)'], ['Asia/Dubai', 'UAE (Dubai)'], ['Asia/Riyadh', 'Saudi Arabia (Riyadh, Jeddah)'], ['Asia/Qatar', 'Qatar (Doha)'],
    ['Asia/Kolkata', 'India (Delhi)'], ['Asia/Kathmandu', 'Nepal (Kathmandu)'], ['Asia/Dhaka', 'Bangladesh (Dhaka)'], ['Asia/Bangkok', 'Thailand (Bangkok)'],
    ['Asia/Kuala_Lumpur', 'Malaysia (Kuala Lumpur)'], ['Asia/Singapore', 'Singapore'], ['Asia/Shanghai', 'China (Beijing)'], ['Asia/Tokyo', 'Japan (Tokyo)'],
    ['Australia/Sydney', 'Australia (Sydney)'], ['Australia/Perth', 'Australia (Perth)'], ['Pacific/Auckland', 'New Zealand (Auckland)'], ['Europe/Istanbul', 'Turkey (Istanbul)'],
    ['Europe/Moscow', 'Russia (Moscow)'], ['Africa/Cairo', 'Egypt (Cairo)'], ['Africa/Nairobi', 'Kenya (Nairobi)'], ['Europe/Berlin', 'Germany, France, Italy (Berlin)'],
    ['Europe/London', 'UK (London)'], ['America/Toronto', 'Canada East (Toronto)'], ['America/New_York', 'US East (New York)'], ['America/Chicago', 'US Central (Chicago)'],
    ['America/Denver', 'US Mountain (Denver)'], ['America/Los_Angeles', 'US West (Los Angeles)'], ['America/Vancouver', 'Canada West (Vancouver)']];
  const ZONE_NAME = new Map(ZONES);
  const fmts = new Map();

  /** Minutes the zone is ahead of UTC at instant ms (daylight saving included). */
  function offset(ms, tz) {
    if (!fmts.has(tz)) fmts.set(tz, new Intl.DateTimeFormat('en-GB', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }));
    const p = {};
    for (const x of fmts.get(tz).formatToParts(new Date(ms))) p[x.type] = Number(x.value);
    return Math.round((Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute) - Math.floor(ms / 60000) * 60000) / 60000);
  }
  const hhmm = m => { const x = ((m % 1440) + 1440) % 1440; return String(Math.floor(x / 60)).padStart(2, '0') + ':' + String(x % 60).padStart(2, '0'); };
  const hours = m => { const h = Math.floor(Math.abs(m) / 60), mi = Math.abs(m) % 60; return (h ? h + ' h' : '') + (h && mi ? ' ' : '') + (mi ? mi + ' min' : '') || '0 h'; };

  function parseClock(s, label) {
    const m = /^(\d{1,2}):(\d{2})$/.exec(String(s || '').trim());
    if (!m) L.fail(`${label}: enter a 24-hour time like 23:00 or 06:30.`);
    const h = Number(m[1]), mi = Number(m[2]);
    if (h > 23 || mi > 59) L.fail(`${label}: enter a real time between 00:00 and 23:59.`);
    return h * 60 + mi;
  }

  /**
   * Plan: diff = destination minus home (minutes). East (diff > 0) moves sleep earlier, west later,
   * by `step` minutes a night for `days` nights, never past the full difference.
   */
  function plan(diff, bed, wake, days, step) {
    const dir = diff > 0 ? -1 : 1, total = Math.abs(diff);
    const evening = bed < 720 ? bed + 1440 : bed; // a bedtime after midnight belongs to the night before
    const nights = [];
    for (let k = 1; k <= days; k++) {
      const s = Math.min(total, k * step);
      nights.push({ k, shift: s, bed: evening + dir * s, wake: wake + dir * s });
    }
    const done = days ? nights[nights.length - 1].shift : 0;
    const left = total - done;
    const perDay = diff > 0 ? 60 : 90; // rule of thumb: about 1 h a day eastward, 1.5 h westward
    return { nights, done, left, adaptDays: Math.ceil(left / perDay), bodyBed: evening + dir * done + diff };
  }

  const bedText = b => hhmm(b) + (b >= 1440 ? ' (after midnight)' : '');

  const spec = {
    inputs: [
      { id: 'from', label: 'Flying from', type: 'select', value: 'Asia/Karachi', options: ZONES.map(([v, l]) => ({ value: v, label: l })) },
      { id: 'to', label: 'Flying to', type: 'select', value: 'Europe/London', options: ZONES.map(([v, l]) => ({ value: v, label: l })) },
      { id: 'date', label: 'Departure date', type: 'date', value: '2027-01-20' },
      { id: 'bed', label: 'Usual bedtime (24-hour)', type: 'text', value: '23:00' },
      { id: 'wake', label: 'Usual wake-up time (24-hour)', type: 'text', value: '07:00' },
      { id: 'days', label: 'Nights to prepare before the flight', type: 'number', value: '3' },
      { id: 'step', label: 'Shift per night (minutes)', type: 'number', value: '60', help: '30 to 60 minutes a night is gentle; up to 90 works for most people.' }
    ],
    compute(v) {
      const from = v.from, to = v.to;
      if (!ZONE_NAME.has(from)) L.fail('Choose the place you fly from in the list.');
      if (!ZONE_NAME.has(to)) L.fail('Choose the place you fly to in the list.');
      const date = L.parseDate(v.date, 'departure date', { minYear: 1970, maxYear: 2100 });
      const bed = parseClock(v.bed, 'Bedtime'), wake = parseClock(v.wake, 'Wake-up time');
      const sleep = ((wake - bed) % 1440 + 1440) % 1440;
      if (sleep < 240 || sleep > 720) L.fail(`Bedtime ${hhmm(bed)} to wake-up ${hhmm(wake)} is ${hours(sleep)} of sleep. Enter times 4 to 12 hours apart.`);
      const days = L.num(v.days, 'Nights to prepare', { integer: true, min: 0, max: 7 });
      const step = L.num(v.step, 'Shift per night', { integer: true, min: 15, max: 120 });
      const noon = date.getTime() + 12 * 3600000;
      const diff = offset(noon, to) - offset(noon, from);
      const fromName = ZONE_NAME.get(from), toName = ZONE_NAME.get(to);
      if (diff === 0) {
        return { items: [{ label: 'Time difference', value: `none: ${toName} keeps the same clock as ${fromName} on ${L.formatDate(date)}` }, { label: 'Sleep shift needed', value: 'none' }, { label: 'Keep your usual sleep', value: `${hhmm(bed)} to ${hhmm(wake)}` }],
          table: { caption: 'Nothing to change', columns: ['Night of', 'Bedtime', 'Wake-up'], rows: [[L.formatDate(date), hhmm(bed), hhmm(wake)]] } };
      }
      const p = plan(diff, bed, wake, days, step);
      const east = diff > 0;
      const rows = p.nights.map(n => [L.formatDate(L.addDays(date, n.k - days - 1)), `${east ? 'earlier' : 'later'} by ${hours(n.shift)}`, bedText(n.bed), hhmm(n.wake)]);
      const items = [
        { label: 'Time difference', value: `${toName} is ${hours(diff)} ${east ? 'ahead of' : 'behind'} ${fromName} on ${L.formatDate(date)}` },
        { label: 'Direction', value: east ? 'Eastward: go to bed and get up earlier' : 'Westward: go to bed and get up later' },
        { label: 'Shifted before you fly', value: days ? `${hours(p.done)} of ${hours(diff)}` : 'nothing (0 nights chosen)' },
        { label: 'Left to adjust after arrival', value: p.left ? `${hours(p.left)}, about ${p.adaptDays} day${p.adaptDays === 1 ? '' : 's'}` : 'nothing, you will already be on local time' },
        { label: 'Your body\u2019s bedtime on arrival', value: `${hhmm(p.bodyBed)} ${toName.split(' (')[0]} time (aim for ${hhmm(bed)})` },
        { label: 'Light', value: east ? 'Get bright light soon after waking; dim screens and lights for 2 hours before bed' : 'Get bright light in the late afternoon and evening; keep mornings dim until your new wake-up time' }
      ];
      if (Math.abs(diff) >= 600) items.push({ label: 'Long shift', value: 'For 10 hours or more, plan to keep adjusting for a few days after arrival; move meals with your sleep times.' });
      return {
        items,
        table: { caption: `Nights before departure (times in ${fromName.split(' (')[0]} time)`, columns: ['Night of', 'Change', 'Bedtime', 'Wake-up'],
          rows: rows.length ? rows : [[L.formatDate(date), 'no change', bedText(bed < 720 ? bed + 1440 : bed), hhmm(wake)]] },
        note: 'A general rule-of-thumb plan, not medical advice. The time difference is for your departure date; if a clock change happens on the way, it may differ by an hour. Adjusting usually takes about a day per hour eastward and a day per 1.5 hours westward.'
      };
    }
  };
  return { meta, spec, offset, plan };
});
