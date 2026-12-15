(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'unix-timestamp-converter', name: 'Unix Timestamp Converter', tagline: 'Convert between Unix time and readable dates',
    features: ['Seconds or milliseconds detected automatically', 'UTC and your local time', 'Date to timestamp too'] };
  function fromTimestamp(raw) {
    const n = L.num(raw, 'Timestamp');
    const ms = Math.abs(n) >= 1e11 ? n : n * 1000; // 11+ digits = milliseconds
    const d = new Date(ms);
    if (isNaN(d.getTime())) L.fail('That timestamp is out of range.');
    return { ms, iso: d.toISOString(), unit: Math.abs(n) >= 1e11 ? 'milliseconds' : 'seconds' };
  }
  function toTimestamp(iso) {
    const t = Date.parse(iso);
    if (isNaN(t)) L.fail('Enter a date like 2026-12-15T10:30:00Z.');
    return { seconds: Math.floor(t / 1000), ms: t };
  }
  const spec = {
    inputs: [
      { id: 'mode', label: 'Convert', type: 'select', value: 'from', options: [{ value: 'from', label: 'Timestamp → date' }, { value: 'to', label: 'Date → timestamp' }] },
      { id: 'ts', label: 'Unix timestamp', type: 'text', value: '1765800000' },
      { id: 'date', label: 'Date and time (ISO, e.g. 2026-12-15T10:30:00Z)', type: 'text', value: '2026-12-15T10:30:00Z' }
    ],
    compute(v) {
      if (v.mode === 'to') {
        const r = toTimestamp(v.date);
        return { items: [{ label: 'Unix seconds', value: String(r.seconds) }, { label: 'Milliseconds', value: String(r.ms) }] };
      }
      const r = fromTimestamp(v.ts);
      const d = new Date(r.ms);
      return { items: [{ label: 'UTC', value: r.iso }, { label: 'Your local time', value: d.toString() }, { label: 'Read as', value: r.unit }] };
    }
  };
  return { meta, spec, fromTimestamp, toTimestamp };
});
