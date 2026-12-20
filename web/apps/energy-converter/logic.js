(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'energy-converter', name: 'Energy Converter', tagline: 'Joules, calories, kWh and BTU', features: ['Electricity units (kWh) and food calories', 'BTU, and MMBtu for gas prices', 'All units at once'] };
  const UNITS = [
    { id: 'j', label: 'Joules', factor: 1 }, { id: 'kj', label: 'Kilojoules', factor: 1000 }, { id: 'cal', label: 'Calories (small)', factor: 4.184 },
    { id: 'kcal', label: 'Kilocalories (food Calories)', factor: 4184 }, { id: 'wh', label: 'Watt-hours', factor: 3600 },
    { id: 'kwh', label: 'Kilowatt-hours (units)', factor: 3.6e6 }, { id: 'btu', label: 'BTU', factor: 1055.05585262 },
    { id: 'ev', label: 'Electronvolts', factor: 1.602176634e-19 }, { id: 'mmbtu', label: 'MMBtu (million BTU, gas)', factor: 1055055852.62 }];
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
      { id: 'value', label: 'Value', type: 'number', value: '1' },
      { id: 'from', label: 'From', type: 'select', value: 'kwh', options: OPTIONS },
      { id: 'to', label: 'To', type: 'select', value: 'kcal', options: OPTIONS }
    ],
    compute(v) {
      const x = L.num(v.value, 'Value', { min: 0 });
      const c = convertAll(UNITS, x, v.from, v.to || 'kcal');
      const joules = c.rows.find(r => r.id === 'j').value;
      return result(c, v.from, [{ label: 'Runs a 100 W bulb for', value: show(joules / 100 / 3600) + ' hours' }],
        'One electricity unit on your bill is 1 kWh. Food labels use kilocalories (kcal), written as Calories. Gas prices in Pakistan are set in rupees per MMBtu (million BTU).');
    }
  };
  return { meta, spec, UNITS, show };
});
