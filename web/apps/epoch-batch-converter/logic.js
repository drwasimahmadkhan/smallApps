(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'epoch-batch-converter', name: 'Epoch Batch Converter', tagline: 'Convert many timestamps at once',
    features: ['One timestamp or date per line, thousands at a time', 'Seconds, milliseconds, microseconds or nanoseconds, detected from the length', 'Dates and times turned back into epoch seconds and milliseconds', 'UTC and a local time at any offset (Pakistan is UTC+05:00)', 'Exact to the nanosecond, and before 1970 too']
  };

  const UNIT_NS = { s: 1000000000n, ms: 1000000n, us: 1000n, ns: 1n };
  const UNIT_NAME = { s: 'seconds', ms: 'milliseconds', us: 'microseconds', ns: 'nanoseconds' };
  const MAX_MS = 8640000000000000n;
  const MAX_LINES = 10000;

  /** "+05:00", "-3:30", "+0530", "+5", "UTC", "Z" -> minutes east of UTC. */
  function parseOffset(text) {
    const s = String(text === undefined || text === null ? '' : text).trim().toUpperCase().replace(/^(UTC|GMT)\s*/, '');
    if (s === '' || s === 'Z') return 0;
    const m = /^([+-]?)(\d{1,2})(?::?(\d{2}))?$/.exec(s);
    if (!m) L.fail('Enter the UTC offset like +05:00 (Pakistan), -04:00 or 0 for UTC.');
    const mins = (Number(m[2]) * 60 + Number(m[3] || 0)) * (m[1] === '-' ? -1 : 1);
    if (Number(m[3] || 0) >= 60 || mins < -12 * 60 || mins > 14 * 60) L.fail('The UTC offset must be between -12:00 and +14:00.');
    return mins;
  }
  function offsetText(mins) {
    const a = Math.abs(mins);
    return (mins < 0 ? '-' : '+') + String(Math.floor(a / 60)).padStart(2, '0') + ':' + String(a % 60).padStart(2, '0');
  }

  function floorDiv(a, b) { const q = a / b; return (a % b !== 0n && (a < 0n) !== (b < 0n)) ? q - 1n : q; }

  /** Format a time given as total nanoseconds since the epoch, shifted by `offsetMin`. */
  function stamp(ns, offsetMin, iso) {
    const ms = floorDiv(ns, 1000000n);
    const subNs = Number(ns - ms * 1000000n);
    const d = new Date(Number(ms) + offsetMin * 60000);
    let frac = String(d.getUTCMilliseconds()).padStart(3, '0') + (subNs ? String(subNs).padStart(6, '0') : '');
    frac = frac.replace(/0+$/, '');
    const y = d.getUTCFullYear();
    const ys = y >= 0 && y <= 9999 ? String(y).padStart(4, '0') : (y < 0 ? '-' : '+') + String(Math.abs(y)).padStart(6, '0');
    const p = n => String(n).padStart(2, '0');
    const date = `${ys}-${p(d.getUTCMonth() + 1)}-${p(d.getUTCDate())}`;
    const time = `${p(d.getUTCHours())}:${p(d.getUTCMinutes())}:${p(d.getUTCSeconds())}${frac ? '.' + frac : ''}`;
    return { text: iso ? `${date}T${time}Z` : `${date} ${time} ${offsetText(offsetMin)}`, weekday: L.WEEKDAYS[d.getUTCDay()] };
  }

  function detectUnit(digits) {
    const n = digits.replace(/^0+(?=\d)/, '').length;
    return n <= 11 ? 's' : n <= 14 ? 'ms' : n <= 17 ? 'us' : 'ns';
  }

  const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,9}))?)?)?\s*(Z|[+-]\d{2}:?\d{2})?$/i;

  /** Convert one line. Returns { kind, ns } or { error }. */
  function convertLine(line, unit, offsetMin) {
    const s = line.trim().replace(/[_\s](?=\d)/g, '');
    const num = /^([-+]?)(\d+)(?:\.(\d+))?$/.exec(s);
    if (num) {
      if (num[2].length > 25) return { error: 'too many digits' };
      const u = unit === 'auto' ? detectUnit(num[2]) : unit;
      const per = UNIT_NS[u];
      const fracDigits = String(per).length - 1;
      if (num[3] && num[3].length > fracDigits) return { error: `more decimals than ${UNIT_NAME[u]} can hold` };
      let ns = BigInt(num[2]) * per + (num[3] ? BigInt(num[3].padEnd(fracDigits, '0')) : 0n);
      if (num[1] === '-') ns = -ns;
      if (ns / 1000000n > MAX_MS || ns / 1000000n < -MAX_MS) return { error: 'outside the range a date can show (about 275,000 years)' };
      return { kind: `timestamp in ${UNIT_NAME[u]}${unit === 'auto' ? ' (detected)' : ''}`, ns };
    }
    const m = DATE_RE.exec(line.trim());
    if (m) {
      const [y, mo, d, h, mi, se] = [1, 2, 3, 4, 5, 6].map(i => Number(m[i] || 0));
      const t = Date.UTC(y, mo - 1, d, h, mi, se);
      const dt = new Date(t);
      if (dt.getUTCFullYear() !== y || dt.getUTCMonth() !== mo - 1 || dt.getUTCDate() !== d || h > 23 || mi > 59 || se > 59) return { error: 'not a real date or time' };
      let off = offsetMin, zone = `at ${offsetText(offsetMin)}`;
      if (m[8]) { off = m[8].toUpperCase() === 'Z' ? 0 : parseOffset(m[8].length === 5 ? m[8].slice(0, 3) + ':' + m[8].slice(3) : m[8]); zone = `at ${offsetText(off)}`; }
      const frac = m[7] ? BigInt(m[7].padEnd(9, '0')) : 0n;
      const ns = (BigInt(t) - BigInt(off) * 60000n) * 1000000n + frac;
      return { kind: `date and time ${zone}`, ns };
    }
    return { error: 'not a number or a date like 2026-12-16 09:30' };
  }

  const spec = {
    inputs: [
      { id: 'lines', label: 'Timestamps or dates (one per line)', type: 'textarea', rows: 10, wide: true, value: '1700000000\n1700000000123\n1000000000\n-86400\n2026-12-16 09:30\n2026-12-16T09:30:00Z' },
      { id: 'unit', label: 'Numbers are in', type: 'select', value: 'auto', options: [{ value: 'auto', label: 'Detect from length (10 digits = s, 13 = ms, 16 = µs, 19 = ns)' }, { value: 's', label: 'Seconds' }, { value: 'ms', label: 'Milliseconds' }, { value: 'us', label: 'Microseconds' }, { value: 'ns', label: 'Nanoseconds' }] },
      { id: 'offset', label: 'Local time zone (UTC offset)', type: 'text', value: '+05:00', help: 'Pakistan is +05:00, UAE +04:00, UK +00:00 (+01:00 in summer). Dates without a zone are read in this offset.' }
    ],
    compute(v) {
      const offsetMin = parseOffset(v.offset);
      if (!['auto', 's', 'ms', 'us', 'ns'].includes(v.unit)) L.fail('Choose the unit of the numbers.');
      const lines = L.lines(v.lines).map(l => l.trim()).filter(Boolean);
      if (!lines.length) L.fail('Paste at least one timestamp or date, one per line.');
      if (lines.length > MAX_LINES) L.fail(`Paste at most ${MAX_LINES.toLocaleString('en-US')} lines at a time.`);
      const out = lines.map(l => ({ line: l, ...convertLine(l, v.unit, offsetMin) }));
      const good = out.filter(o => !o.error);
      if (!good.length) L.fail('None of the lines is a timestamp or a date. Example: 1700000000 or 2026-12-16 09:30');
      const sorted = good.map(o => o.ns).sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
      const bad = out.length - good.length;
      return {
        items: [
          { label: 'Converted', value: `${good.length} of ${out.length} line${out.length === 1 ? '' : 's'}` },
          { label: 'Could not read', value: bad ? `${bad} line${bad === 1 ? '' : 's'} (marked in the table)` : 'none' },
          { label: 'Earliest', value: stamp(sorted[0], 0, true).text },
          { label: 'Latest', value: stamp(sorted[sorted.length - 1], 0, true).text },
          { label: 'Local times shown at', value: `UTC${offsetText(offsetMin)}` }
        ],
        table: {
          caption: 'Each line converted',
          columns: ['Input', 'Read as', 'UTC (ISO 8601)', `Local (UTC${offsetText(offsetMin)})`, 'Day', 'Epoch seconds', 'Epoch milliseconds'],
          rows: out.map(o => {
            if (o.error) return [o.line, 'Could not read: ' + o.error, '—', '—', '—', '—', '—'];
            const loc = stamp(o.ns, offsetMin, false);
            const secs = floorDiv(o.ns, 1000000000n), rem = o.ns - secs * 1000000000n;
            return [o.line, o.kind, stamp(o.ns, 0, true).text, loc.text, loc.weekday, String(secs) + (rem ? '.' + String(rem).padStart(9, '0').replace(/0+$/, '') : ''), String(floorDiv(o.ns, 1000000n))];
          })
        },
        note: 'Epoch time counts from 1970-01-01 00:00:00 UTC and ignores leap seconds, as Unix does. A fixed offset does not follow daylight saving time.'
      };
    }
  };
  return { meta, spec, convertLine, parseOffset, stamp };
});
