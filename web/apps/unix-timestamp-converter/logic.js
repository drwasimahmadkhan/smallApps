(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'unix-timestamp-converter', name: 'Unix Timestamp Converter', tagline: 'Convert between Unix time and readable dates',
    features: ['Seconds, milliseconds, microseconds or nanoseconds detected automatically', 'UTC and your local time', 'Date to timestamp too, with time zone offsets'] };
  // Size decides the unit: up to 11 digits = seconds (to year 5138), then ms, µs, ns.
  const UNITS = [[1e17, 1e-6, 'nanoseconds'], [1e14, 1e-3, 'microseconds'], [1e11, 1, 'milliseconds'], [0, 1000, 'seconds']];
  function fromTimestamp(raw, unit) {
    const n = L.num(raw, 'Timestamp');
    const u = unit && unit !== 'auto' ? UNITS.find(x => x[2] === unit) : UNITS.find(x => Math.abs(n) >= x[0]);
    if (!u) L.fail('Choose a timestamp unit.');
    const ms = n * u[1];
    const d = new Date(ms);
    if (isNaN(d.getTime())) L.fail('That timestamp is out of range (beyond the year 275760).');
    return { ms, iso: d.toISOString(), unit: u[2] };
  }
  /** Strict ISO-like date-time; a missing zone means UTC (never the browser's zone). */
  function toTimestamp(iso) {
    const m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,3})\d*)?)?)?\s*(Z|[+-]\d{2}:?\d{2})?$/i.exec(String(iso || '').trim());
    if (!m) L.fail('Enter a date like 2026-12-15T10:30:00Z or 2026-12-15 15:30+05:00.');
    const [y, mo, d, h, mi, s] = [m[1], m[2], m[3], m[4] || 0, m[5] || 0, m[6] || 0].map(Number);
    if (mo < 1 || mo > 12 || d < 1 || d > L.daysInMonth(y, mo - 1) || h > 23 || mi > 59 || s > 59) L.fail('That is not a real date and time.');
    let t = Date.UTC(y, mo - 1, d, h, mi, s, Number((m[7] || '0').padEnd(3, '0')));
    if (m[8] && m[8].toUpperCase() !== 'Z') {
      const z = /([+-])(\d{2}):?(\d{2})/.exec(m[8]);
      t -= (z[1] === '-' ? -1 : 1) * (Number(z[2]) * 60 + Number(z[3])) * 60000;
    }
    return { seconds: Math.floor(t / 1000), ms: t, zone: m[8] ? m[8].toUpperCase() : 'none given, read as UTC' };
  }
  const spec = {
    inputs: [
      { id: 'mode', label: 'Convert', type: 'select', value: 'from', options: [{ value: 'from', label: 'Timestamp → date' }, { value: 'to', label: 'Date → timestamp' }] },
      { id: 'ts', label: 'Unix timestamp', type: 'text', value: '1765800000' },
      { id: 'unit', label: 'Timestamp unit', type: 'select', value: 'auto', options: [{ value: 'auto', label: 'Detect from size' }, { value: 'seconds', label: 'Seconds' }, { value: 'milliseconds', label: 'Milliseconds' }, { value: 'microseconds', label: 'Microseconds' }, { value: 'nanoseconds', label: 'Nanoseconds' }] },
      { id: 'date', label: 'Date and time (ISO, e.g. 2026-12-15T10:30:00Z)', type: 'text', value: '2026-12-15T10:30:00Z' }
    ],
    compute(v) {
      if (v.mode === 'to') {
        const r = toTimestamp(v.date);
        return { items: [{ label: 'Unix seconds', value: String(r.seconds) }, { label: 'Milliseconds', value: String(r.ms) }, { label: 'UTC', value: new Date(r.ms).toISOString() }, { label: 'Time zone in input', value: r.zone }] };
      }
      const r = fromTimestamp(v.ts, v.unit);
      const d = new Date(r.ms);
      return { items: [{ label: 'UTC', value: r.iso }, { label: 'Your local time', value: d.toString() }, { label: 'Read as', value: r.unit }, { label: 'Day (UTC)', value: L.longDate(d) }] };
    }
  };
  return { meta, spec, fromTimestamp, toTimestamp };
});
