(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'time-converter', name: 'Time Converter', tagline: 'Seconds to years and in between', features: ['Seconds up to years in one view', 'Calendar-average month and year', 'Handy for timeouts and durations'] };
  const UNITS = [
    { id: 'ms', label: 'Milliseconds', factor: 0.001 }, { id: 's', label: 'Seconds', factor: 1 }, { id: 'min', label: 'Minutes', factor: 60 },
    { id: 'h', label: 'Hours', factor: 3600 }, { id: 'd', label: 'Days', factor: 86400 }, { id: 'wk', label: 'Weeks', factor: 604800 },
    { id: 'mo', label: 'Months (average 30.44 days)', factor: 2629746 }, { id: 'yr', label: 'Years (365.2425 days)', factor: 31556952 }];
  const OPTIONS = UNITS.map(u => ({ value: u.id, label: u.label }));
  /** Seconds as "D d H h M min S s", leaving out leading zero parts. */
  function breakdown(sec) {
    let s = Math.round(sec * 1000) / 1000;
    const parts = [];
    [[86400, 'd'], [3600, 'h'], [60, 'min']].forEach(([size, name]) => {
      const n = Math.floor(s / size);
      if (n > 0 || parts.length) parts.push(n.toLocaleString('en-US') + ' ' + name);
      s -= n * size;
    });
    parts.push(L.fmtSmart(Math.round(s * 1000) / 1000, 3) + ' s');
    return parts.join(' ');
  }
  const SUP = { '-': '⁻', 0: '⁰', 1: '¹', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶', 7: '⁷', 8: '⁸', 9: '⁹' };
  /** Readable number: about 8 significant digits, powers of ten for very small or very large values. */
  function show(n) {
    if (!Number.isFinite(n)) return '—';
    const a = Math.abs(n);
    if (a === 0) return '0';
    if (a < 1e-6 || a >= 1e15) {
      const p = n.toExponential(5).split('e');
      return String(Number(p[0])) + ' × 10' + String(Number(p[1])).replace(/./g, c => SUP[c]);
    }
    return L.fmtSmart(n, Math.min(12, Math.max(0, 7 - Math.floor(Math.log10(a)))));
  }
  /** Converts x into every unit and picks the target unit; refuses unknown units and overflow. */
  function convertAll(units, x, from, to) {
    const rows = L.convertUnits(units, x, from);
    if (rows.some(r => !Number.isFinite(r.value))) L.fail('That number is too large to convert.');
    const target = rows.find(r => r.id === to);
    if (!target) L.fail('Choose a unit to convert to.');
    return { rows, target };
  }
  function result(c, from, extra, note) {
    const others = c.rows.filter(r => r.id !== from && r.id !== c.target.id).slice(0, 3);
    return {
      items: [{ label: c.target.label, value: show(c.target.value) }].concat(extra || [], others.map(r => ({ label: r.label, value: show(r.value) }))),
      table: { caption: 'All units', columns: ['Unit', 'Value'], rows: c.rows.map(r => [r.label, show(r.value)]) },
      note: note || ''
    };
  }
  const spec = {
    inputs: [
      { id: 'value', label: 'Value', type: 'number', value: '1' },
      { id: 'from', label: 'From', type: 'select', value: 'h', options: OPTIONS },
      { id: 'to', label: 'To', type: 'select', value: 'min', options: OPTIONS }
    ],
    compute(v) {
      const x = L.num(v.value, 'Value', { min: 0 });
      const c = convertAll(UNITS, x, v.from, v.to || 'min');
      const sec = c.rows.find(r => r.id === 's').value;
      // Only for a minute or more: below that it repeats the seconds line, and tiny values would round to "0 s".
      const extra = sec >= 60 && sec < 1e13 ? [{ label: 'Days, hours, minutes, seconds', value: breakdown(sec) }] : [];
      return result(c, v.from, extra, 'Months and years use calendar averages; use Date Difference for exact dates.');
    }
  };
  return { meta, spec, UNITS, show, breakdown };
});
