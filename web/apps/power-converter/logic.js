(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'power-converter', name: 'Power Converter', tagline: 'Watts, horsepower and more', features: ['Watts, kilowatts and horsepower', 'AC tonnage and BTU per hour', 'All units at once'] };
  const UNITS = [
    { id: 'w', label: 'Watts', factor: 1 }, { id: 'kw', label: 'Kilowatts', factor: 1000 }, { id: 'mw', label: 'Megawatts', factor: 1e6 },
    { id: 'hp', label: 'Horsepower (mechanical)', factor: 745.69987158227 }, { id: 'ps', label: 'Horsepower (metric, PS)', factor: 735.49875 },
    { id: 'btuh', label: 'BTU per hour', factor: 0.29307107 }, { id: 'ton', label: 'Tons of refrigeration (AC ton)', factor: 3516.8528420667 }];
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
      { id: 'value', label: 'Value', type: 'number', value: '1.5' },
      { id: 'from', label: 'From', type: 'select', value: 'ton', options: OPTIONS },
      { id: 'to', label: 'To', type: 'select', value: 'btuh', options: OPTIONS }
    ],
    compute(v) {
      const x = L.num(v.value, 'Value', { min: 0 });
      const c = convertAll(UNITS, x, v.from, v.to || 'btuh');
      const kw = c.rows.find(r => r.id === 'kw').value;
      return result(c, v.from, [{ label: 'Energy per hour at this power', value: show(kw) + ' kWh (units)' }],
        'An AC ton is cooling output, not electricity used: a 1.5 ton inverter AC usually draws about 1 to 2 kW.');
    }
  };
  return { meta, spec, UNITS, show };
});
