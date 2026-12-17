(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'length-converter', name: 'Length Converter', tagline: 'Metres, feet, inches, miles and more', features: ['Metric, imperial and nautical units', 'All units at once', 'Includes gaz (yard) used in Pakistan'] };
  const UNITS = [
    { id: 'm', label: 'Metres', factor: 1 }, { id: 'km', label: 'Kilometres', factor: 1000 }, { id: 'cm', label: 'Centimetres', factor: 0.01 },
    { id: 'mm', label: 'Millimetres', factor: 0.001 }, { id: 'in', label: 'Inches', factor: 0.0254 }, { id: 'ft', label: 'Feet', factor: 0.3048 },
    { id: 'yd', label: 'Yards (gaz)', factor: 0.9144 }, { id: 'mi', label: 'Miles', factor: 1609.344 }, { id: 'nmi', label: 'Nautical miles', factor: 1852 }, { id: 'um', label: 'Micrometres', factor: 1e-6 }];
  const OPTIONS = UNITS.map(u => ({ value: u.id, label: u.label }));
  /** Length in metres as feet and inches, e.g. 1.75 m -> 5 ft 8.9 in. */
  function feetInches(m) {
    const totalIn = Math.round(m / 0.0254 * 10) / 10;
    const ft = Math.floor(totalIn / 12);
    return ft.toLocaleString('en-US') + ' ft ' + L.fmtSmart(Math.round((totalIn - ft * 12) * 10) / 10, 1) + ' in';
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
    if (x > 0 && rows.some(r => r.value === 0)) L.fail('That number is too small to convert.');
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
      { id: 'from', label: 'From', type: 'select', value: 'm', options: OPTIONS },
      { id: 'to', label: 'To', type: 'select', value: 'ft', options: OPTIONS }
    ],
    compute(v) {
      const x = L.num(v.value, 'Value', { min: 0 });
      const c = convertAll(UNITS, x, v.from, v.to || 'ft');
      const metres = c.rows.find(r => r.id === 'm').value;
      const extra = metres < 1e9 ? [{ label: 'Feet and inches', value: feetInches(metres) }] : [];
      return result(c, v.from, extra, '1 inch = 2.54 cm exactly; 1 gaz (yard) = 3 feet = 0.9144 m.');
    }
  };
  return { meta, spec, UNITS, show, feetInches };
});
