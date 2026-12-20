(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'hijri-date-converter', name: 'Hijri Date Converter', tagline: 'Convert between Gregorian and Hijri dates',
    features: ['Gregorian to Hijri and Hijri to Gregorian', 'Standard tabular (civil) Islamic calendar', 'Adjust by a day or two to match local moon sighting', 'All 12 month starts of the Hijri year, for planning Ramadan and Eid'] };

  const MONTHS = ['Muharram', 'Safar', 'Rabi al-Awwal', 'Rabi al-Thani', 'Jumada al-Ula', 'Jumada al-Akhirah', 'Rajab', "Sha'ban", 'Ramadan', 'Shawwal', "Dhu al-Qa'dah", 'Dhu al-Hijjah'];
  const EPOCH = 1948440;      // Julian Day Number of 1 Muharram 1 AH (Friday 16 July 622, Julian calendar)
  const UNIX_JDN = 2440588;   // Julian Day Number of 1970-01-01
  const MIN_JDN = EPOCH, MAX_HY = 1800;

  /** Leap years have 355 days: 11 of every 30 years (2, 5, 7, 10, 13, 16, 18, 21, 24, 26, 29). */
  function isLeap(y) { return ((14 + 11 * y) % 30 + 30) % 30 < 11; }
  function monthLength(y, m) { return m % 2 === 1 || (m === 12 && isLeap(y)) ? 30 : 29; }
  function hijriToJdn(y, m, d) { return d + Math.ceil(29.5 * (m - 1)) + (y - 1) * 354 + Math.floor((3 + 11 * y) / 30) + EPOCH - 1; }
  function jdnToHijri(j) {
    let y = Math.floor((30 * (j - EPOCH) + 10646) / 10631);
    while (hijriToJdn(y + 1, 1, 1) <= j) y++;
    while (hijriToJdn(y, 1, 1) > j) y--;
    let m = 12;
    while (m > 1 && hijriToJdn(y, m, 1) > j) m--;
    return { y, m, d: j - hijriToJdn(y, m, 1) + 1 };
  }
  function dateToJdn(dt) { return Math.round(dt.getTime() / L.DAY_MS) + UNIX_JDN; }
  function jdnToDate(j) { return new Date((j - UNIX_JDN) * L.DAY_MS); }

  function hijriText(h) { return `${h.d} ${MONTHS[h.m - 1]} ${h.y} AH`; }

  /** Gregorian ISO date -> Hijri, with `adjust` days added to the Hijri side (local moon sighting). */
  function toHijri(iso, adjust) {
    const dt = L.parseDate(iso, 'Gregorian date', { minYear: 622, maxYear: 2300 });
    const j = dateToJdn(dt) + (adjust || 0);
    if (j < MIN_JDN) L.fail('The Hijri calendar starts on 19 July 622 (Gregorian). Enter a later date.');
    return jdnToHijri(j);
  }
  /** Hijri y/m/d -> Gregorian Date (UTC). */
  function toGregorian(y, m, d, adjust) {
    if (d > monthLength(y, m)) L.fail(`${MONTHS[m - 1]} ${y} has ${monthLength(y, m)} days in the tabular calendar. With moon sighting it can have 30, so use day ${monthLength(y, m)} and the adjustment instead.`);
    const j = hijriToJdn(y, m, d) - (adjust || 0);
    if (j < MIN_JDN) L.fail('That is before the start of the Hijri calendar.');
    return jdnToDate(j);
  }

  const ADJUST = { '-2': -2, '-1': -1, '0': 0, '1': 1, '2': 2 };

  const spec = {
    inputs: [
      { id: 'dir', label: 'Convert', type: 'select', value: 'g2h', options: [{ value: 'g2h', label: 'Gregorian to Hijri' }, { value: 'h2g', label: 'Hijri to Gregorian' }] },
      { id: 'gdate', label: 'Gregorian date', type: 'date', value: () => L.todayISO() },
      { id: 'hd', label: 'Hijri day', type: 'number', value: '1' },
      { id: 'hm', label: 'Hijri month', type: 'select', value: '9', options: MONTHS.map((n, i) => ({ value: String(i + 1), label: (i + 1) + '. ' + n })) },
      { id: 'hy', label: 'Hijri year (AH)', type: 'number', value: '1447' },
      { id: 'adjust', label: 'Local moon-sighting adjustment (days)', type: 'select', value: '0', options: [{ value: '-2', label: '−2' }, { value: '-1', label: '−1 (moon seen a day later)' }, { value: '0', label: '0 (tabular calendar)' }, { value: '1', label: '+1 (moon seen a day earlier)' }, { value: '2', label: '+2' }] }
    ],
    compute(v) {
      const dir = v.dir || 'g2h';
      L.choice({ g2h: 1, h2g: 1 }, dir, 'direction');
      const adj = L.choice(ADJUST, String(v.adjust === undefined || v.adjust === '' ? '0' : v.adjust), 'adjustment');
      let h, g;
      if (dir === 'g2h') {
        h = toHijri(v.gdate, adj);
        g = L.parseDate(v.gdate, 'Gregorian date');
      } else {
        const y = L.num(v.hy, 'Hijri year', { integer: true, min: 1, max: MAX_HY });
        const m = L.num(v.hm, 'Hijri month', { integer: true, min: 1, max: 12 });
        const d = L.num(v.hd, 'Hijri day', { integer: true, min: 1, max: 30 });
        g = toGregorian(y, m, d, adj);
        h = { y, m, d };
      }
      const items = dir === 'g2h'
        ? [{ label: 'Hijri date', value: hijriText(h) }, { label: 'Day', value: L.WEEKDAYS[g.getUTCDay()] }, { label: 'Gregorian date', value: L.longDate(g) }]
        : [{ label: 'Gregorian date', value: L.longDate(g) }, { label: 'As YYYY-MM-DD', value: L.formatDate(g) }, { label: 'Hijri date', value: hijriText(h) }];
      items.push({ label: 'Days in ' + MONTHS[h.m - 1], value: String(monthLength(h.y, h.m)) + ' (tabular)' },
        { label: 'Hijri year ' + h.y, value: (isLeap(h.y) ? '355 days (leap year)' : '354 days') });
      const rows = MONTHS.map((name, i) => {
        const j = hijriToJdn(h.y, i + 1, 1) - adj;
        return [name, j < MIN_JDN ? '—' : L.longDate(jdnToDate(j)), monthLength(h.y, i + 1)];
      });
      return {
        items,
        table: { caption: 'Month starts in ' + h.y + ' AH', columns: ['Month', 'Starts on (Gregorian)', 'Days'], rows },
        note: 'Uses the standard tabular Islamic calendar (the "Kuwaiti algorithm"). Real month starts depend on moon sighting, so in Pakistan (Ruet-e-Hilal) or Saudi Arabia (Umm al-Qura) a date can differ by a day or two; use the adjustment to match your local calendar. A Hijri day begins at sunset the evening before.'
      };
    }
  };
  return { meta, spec, isLeap, monthLength, hijriToJdn, jdnToHijri, toHijri, toGregorian, MONTHS };
});
