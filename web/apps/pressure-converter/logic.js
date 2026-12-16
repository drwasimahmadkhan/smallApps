(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'pressure-converter', name: 'Pressure Converter', tagline: 'Pascal, bar, psi and atm', features: ['Tyre pressure in psi and bar', 'Blood-pressure style mmHg', 'All units at once'] };
  const UNITS = [
    { id: 'pa', label: 'Pascal', factor: 1 }, { id: 'kpa', label: 'Kilopascal', factor: 1000 }, { id: 'mpa', label: 'Megapascal', factor: 1e6 },
    { id: 'bar', label: 'Bar', factor: 1e5 }, { id: 'mbar', label: 'Millibar (hPa)', factor: 100 }, { id: 'psi', label: 'psi', factor: 6894.757293168 },
    { id: 'atm', label: 'Atmospheres', factor: 101325 }, { id: 'mmhg', label: 'mmHg', factor: 133.322387415 }, { id: 'inhg', label: 'inHg', factor: 3386.388640341 },
    { id: 'kgcm2', label: 'kgf/cm²', factor: 98066.5 }];
  const OPTIONS = UNITS.map(u => ({ value: u.id, label: u.label }));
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
      { id: 'value', label: 'Value', type: 'number', value: '32' },
      { id: 'from', label: 'From', type: 'select', value: 'psi', options: OPTIONS },
      { id: 'to', label: 'To', type: 'select', value: 'bar', options: OPTIONS }
    ],
    compute(v) {
      const x = L.num(v.value, 'Value', { min: 0 });
      const c = convertAll(UNITS, x, v.from, v.to || 'bar');
      const pa = c.rows.find(r => r.id === 'pa').value;
      return result(c, v.from, [{ label: 'Same as a water column of', value: show(pa / (1000 * 9.80665)) + ' m' }],
        'Tyre gauges show pressure above the air around you (gauge pressure). 1 atm = 101,325 Pa ≈ 760 mmHg.');
    }
  };
  return { meta, spec, UNITS, show };
});
