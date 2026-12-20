(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'area-converter', name: 'Area Converter', tagline: 'Square feet, marla, kanal, acres and hectares', features: ['Marla as 225 or 272.25 sq ft', 'Kanal, acre, hectare, square metres', 'All units at once'] };
  const SQFT = 0.09290304;
  const MARLA_SIZES = ['225', '272.25', '250'];
  function units(marlaSqft) {
    return [
      { id: 'sqft', label: 'Square feet', factor: SQFT }, { id: 'sqm', label: 'Square metres', factor: 1 }, { id: 'sqyd', label: 'Square yards (gaz)', factor: 0.83612736 },
      { id: 'marla', label: 'Marla', factor: marlaSqft * SQFT }, { id: 'kanal', label: 'Kanal (20 marla)', factor: 20 * marlaSqft * SQFT },
      { id: 'acre', label: 'Acres', factor: 4046.8564224 }, { id: 'ha', label: 'Hectares', factor: 10000 }, { id: 'sqkm', label: 'Square kilometres', factor: 1e6 }];
  }
  const OPTIONS = units(225).map(u => ({ value: u.id, label: u.label }));
  /** Area in marla as "K kanal M marla". */
  function kanalMarla(marla) {
    const m = Math.round(marla * 100) / 100;
    const k = Math.floor(m / 20);
    return k.toLocaleString('en-US') + ' kanal ' + L.fmtSmart(Math.round((m - k * 20) * 100) / 100, 2) + ' marla';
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
  /** Strict decimal (thousands commas only in groups of three, optional exponent): refuses 0x10, 0b1 and 1,5. */
  function plainNumber(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s !== '' && !/^[+-]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(s)) L.fail(`Enter a plain number for ${label}, like 45 or 1,250.5.`);
    return L.num(s, label, opts);
  }
  const spec = {
    inputs: [
      { id: 'value', label: 'Value', type: 'number', value: '1' },
      { id: 'from', label: 'From', type: 'select', value: 'kanal', options: OPTIONS },
      { id: 'to', label: 'To', type: 'select', value: 'sqft', options: OPTIONS },
      { id: 'marla', label: 'Size of one marla', type: 'select', value: '225', options: [{ value: '225', label: '225 sq ft (most housing societies, DHA, Bahria)' }, { value: '272.25', label: '272.25 sq ft (old revenue standard)' }, { value: '250', label: '250 sq ft (some areas)' }] }
    ],
    compute(v) {
      const x = plainNumber(v.value, 'Value', { min: 0 });
      const size = v.marla === undefined || v.marla === '' ? '225' : String(v.marla);
      if (!MARLA_SIZES.includes(size)) L.fail('Choose the size of one marla.');
      const c = convertAll(units(Number(size)), x, v.from, v.to || 'sqft');
      const marla = c.rows.find(r => r.id === 'marla').value;
      const extra = marla < 1e12 ? [{ label: 'Kanal and marla', value: kanalMarla(marla) }] : [];
      return result(c, v.from, extra, 'Using 1 marla = ' + size + ' sq ft. Marla size differs by area; check your property papers.');
    }
  };
  return { meta, spec, units, show, kanalMarla };
});
