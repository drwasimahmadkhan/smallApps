(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'volume-converter', name: 'Volume Converter', tagline: 'Litres, gallons, cups and more', features: ['US and UK (imperial) gallons, pints and fluid ounces', 'Kitchen cups (metric 250 ml and US 236.6 ml) and spoons', 'Cubic metres, feet and inches', 'Weight of the same volume of water'] };
  const UNITS = [
    { id: 'l', label: 'Litres', factor: 1 }, { id: 'ml', label: 'Millilitres', factor: 0.001 }, { id: 'm3', label: 'Cubic metres', factor: 1000 },
    { id: 'galus', label: 'US gallons', factor: 3.785411784 }, { id: 'galuk', label: 'UK gallons', factor: 4.54609 }, { id: 'ft3', label: 'Cubic feet', factor: 28.316846592 },
    { id: 'cup', label: 'Cups (metric, 250 ml)', factor: 0.25 }, { id: 'tbsp', label: 'Tablespoons (15 ml)', factor: 0.015 }, { id: 'tsp', label: 'Teaspoons (5 ml)', factor: 0.005 },
    { id: 'floz', label: 'US fluid ounces', factor: 0.0295735295625 }, { id: 'cupus', label: 'US cups (236.6 ml)', factor: 0.2365882365 },
    { id: 'ptus', label: 'US pints', factor: 0.473176473 }, { id: 'ptuk', label: 'UK pints', factor: 0.56826125 }, { id: 'flozuk', label: 'UK fluid ounces', factor: 0.0284130625 },
    { id: 'in3', label: 'Cubic inches', factor: 0.016387064 }];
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
      { id: 'from', label: 'From', type: 'select', value: 'l', options: OPTIONS },
      { id: 'to', label: 'To', type: 'select', value: 'galus', options: OPTIONS }
    ],
    compute(v) {
      const x = L.num(v.value, 'Value', { min: 0 });
      const c = convertAll(UNITS, x, v.from, v.to || 'galus');
      const litres = c.rows.find(r => r.id === 'l').value;
      return result(c, v.from, [{ label: 'Weight if it were water', value: show(litres) + ' kg' }],
        'A US gallon (3.785 L) is smaller than a UK gallon (4.546 L), and a US pint (473 ml) is smaller than a UK pint (568 ml). Recipes from Pakistan and most of the world use the metric cup (250 ml); American recipes use the US cup (236.6 ml).');
    }
  };
  return { meta, spec, UNITS, show };
});
