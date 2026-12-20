(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'angle-converter', name: 'Angle Converter', tagline: 'Degrees, radians and gradians', features: ['Degrees, radians, gradians and turns', 'Minutes and seconds of arc', 'Negative angles allowed'] };
  const UNITS = [
    { id: 'deg', label: 'Degrees', factor: 1 }, { id: 'rad', label: 'Radians', factor: 180 / Math.PI }, { id: 'grad', label: 'Gradians', factor: 0.9 },
    { id: 'turn', label: 'Turns', factor: 360 }, { id: 'arcmin', label: 'Minutes of arc', factor: 1 / 60 }, { id: 'arcsec', label: 'Seconds of arc', factor: 1 / 3600 }];
  const OPTIONS = UNITS.map(u => ({ value: u.id, label: u.label }));
  /** Degrees as D° M′ S″ (seconds to two decimals), keeping the sign. */
  function dms(deg) {
    const sign = deg < 0 ? '-' : '';
    let s = Math.round(Math.abs(deg) * 360000) / 100;
    const d = Math.floor(s / 3600); s -= d * 3600;
    const m = Math.floor(s / 60); s = Math.round((s - m * 60) * 100) / 100;
    return sign + d.toLocaleString('en-US') + '° ' + m + '′ ' + L.fmtSmart(s, 2) + '″';
  }
  /** Angle folded into 0 to 360 degrees. */
  function normalise(deg) { const r = ((deg % 360) + 360) % 360; return Math.abs(r - 360) < 1e-9 ? 0 : r; }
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
  /** Strict decimal (thousands commas only in groups of three, optional exponent): refuses 0x10, 0b1 and 1,5. */
  function plainNumber(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s !== '' && !/^[+-]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(s)) L.fail(`Enter a plain number for ${label}, like 45 or 1,250.5.`);
    return L.num(s, label, opts);
  }
  const spec = {
    inputs: [
      { id: 'value', label: 'Value', type: 'number', value: '90' },
      { id: 'from', label: 'From', type: 'select', value: 'deg', options: OPTIONS },
      { id: 'to', label: 'To', type: 'select', value: 'rad', options: OPTIONS }
    ],
    compute(v) {
      const x = plainNumber(v.value, 'Value', { min: -1e15, max: 1e15 });
      const c = convertAll(UNITS, x, v.from, v.to || 'rad');
      const deg = c.rows.find(r => r.id === 'deg').value;
      return result(c, v.from, [{ label: 'Degrees, minutes, seconds', value: dms(deg) }, { label: 'Same direction as (0–360°)', value: show(normalise(deg)) + '°' }],
        'A full turn is 360° = 2π radians = 400 gradians. Negative angles are measured clockwise.');
    }
  };
  return { meta, spec, UNITS, show, dms, normalise };
});
