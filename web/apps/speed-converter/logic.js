(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'speed-converter', name: 'Speed Converter', tagline: 'km/h, mph, m/s and knots', features: ['km/h, mph, m/s, knots and ft/s, by the exact definitions (1 mile = 1,609.344 m, 1 knot = 1,852 m per hour)', 'Time to cover 100 km at that speed, and the time per kilometre', 'Very slow speeds show the time in years too'] };
  const UNITS = [{ id: 'kmh', label: 'km/h', factor: 1 / 3.6 }, { id: 'mph', label: 'mph', factor: 0.44704 }, { id: 'ms', label: 'm/s', factor: 1 }, { id: 'kn', label: 'Knots', factor: 1852 / 3600 }, { id: 'fts', label: 'ft/s', factor: 0.3048 }];
  const OPTIONS = UNITS.map(u => ({ value: u.id, label: u.label }));
  const YEAR = 31557600; // seconds in an average (Julian) year of 365.25 days
  /** Seconds as "H h MM min" (or minutes and seconds when under an hour), with years added from a year up. */
  function duration(sec) {
    const s = Math.round(sec);
    if (s < 3600) return Math.floor(s / 60) + ' min ' + (s % 60) + ' s';
    let h = Math.floor(s / 3600), m = Math.round((s - h * 3600) / 60);
    if (m === 60) { h += 1; m = 0; }
    return h.toLocaleString('en-US') + ' h ' + m + ' min' + (sec >= YEAR ? ` (about ${L.fmt(sec / YEAR, 0)} year${sec / YEAR < 1.5 ? '' : 's'})` : '');
  }
  /** Time to cover a distance in metres at speed in m/s. */
  function timeFor(metres, ms) {
    if (ms <= 0) return 'Never (speed is 0)';
    const sec = metres / ms;
    return sec > 100000 * YEAR ? 'More than 100,000 years' : duration(sec);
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
      { id: 'value', label: 'Speed', type: 'number', value: '100' },
      { id: 'from', label: 'From', type: 'select', value: 'kmh', options: OPTIONS },
      { id: 'to', label: 'To', type: 'select', value: 'mph', options: OPTIONS }
    ],
    compute(v) {
      const x = L.num(v.value, 'Speed', { min: 0 });
      const c = convertAll(UNITS, x, v.from, v.to || 'mph');
      const ms = c.rows.find(r => r.id === 'ms').value;
      const extra = [{ label: 'Time to cover 100 km', value: timeFor(100000, ms) }, { label: 'Pace per km', value: timeFor(1000, ms) }];
      return result(c, v.from, extra, '1 mph = 1.609344 km/h; 1 knot = 1 nautical mile (1,852 m) per hour.');
    }
  };
  return { meta, spec, UNITS, show, timeFor, duration };
});
