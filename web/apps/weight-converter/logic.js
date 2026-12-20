(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'weight-converter', name: 'Weight Converter', tagline: 'Kilograms, pounds, tolas and more', features: ['Metric and imperial units, including stone', 'Tola, masha, ratti and seer', 'Both maunds: the 40 kg market maund used for crop prices and the old 40-seer maund', 'Pounds and ounces, and tola-masha-ratti breakdowns', 'All units at once'] };
  const TOLA = 11.6638038;
  const UNITS = [
    { id: 'kg', label: 'Kilograms', factor: 1000 }, { id: 'g', label: 'Grams', factor: 1 }, { id: 'mg', label: 'Milligrams', factor: 0.001 },
    { id: 'lb', label: 'Pounds', factor: 453.59237 }, { id: 'oz', label: 'Ounces', factor: 28.349523125 }, { id: 't', label: 'Tonnes', factor: 1e6 },
    { id: 'tola', label: 'Tola', factor: TOLA }, { id: 'masha', label: 'Masha (1/12 tola)', factor: TOLA / 12 }, { id: 'ratti', label: 'Ratti (1/8 masha)', factor: TOLA / 96 },
    { id: 'seer', label: 'Seer (80 tola)', factor: TOLA * 80 }, { id: 'maund40', label: 'Maund, market (40 kg)', factor: 40000 },
    { id: 'maund', label: 'Maund, old (40 seer = 37.32 kg)', factor: TOLA * 3200 }, { id: 'ct', label: 'Carats', factor: 0.2 }, { id: 'st', label: 'Stone (14 lb)', factor: 453.59237 * 14 }];
  const OPTIONS = UNITS.map(u => ({ value: u.id, label: u.label }));
  /** Grams as pounds and ounces, ounces to one decimal. */
  function poundsOunces(g) {
    const oz = Math.round(g / 28.349523125 * 10) / 10;
    const lb = Math.floor(oz / 16);
    return lb.toLocaleString('en-US') + ' lb ' + L.fmtSmart(Math.round((oz - lb * 16) * 10) / 10, 1) + ' oz';
  }
  /** Grams as tola, masha and ratti (12 masha = 1 tola, 8 ratti = 1 masha), ratti to one decimal. */
  function tolaMashaRatti(g) {
    const ratti = Math.round(g / (TOLA / 96) * 10) / 10;
    const tola = Math.floor(ratti / 96);
    const masha = Math.floor((ratti - tola * 96) / 8);
    const r = Math.round((ratti - tola * 96 - masha * 8) * 10) / 10;
    return tola.toLocaleString('en-US') + ' tola ' + masha + ' masha ' + L.fmtSmart(r, 1) + ' ratti';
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
      { id: 'from', label: 'From', type: 'select', value: 'kg', options: OPTIONS },
      { id: 'to', label: 'To', type: 'select', value: 'lb', options: OPTIONS }
    ],
    compute(v) {
      const x = L.num(v.value, 'Value', { min: 0 });
      const c = convertAll(UNITS, x, v.from, v.to || 'lb');
      const g = c.rows.find(r => r.id === 'g').value;
      const extra = g < 1e12 ? [{ label: 'Pounds and ounces', value: poundsOunces(g) }, { label: 'Tola, masha, ratti', value: tolaMashaRatti(g) }] : [];
      return result(c, v.from, extra, '1 tola = 11.6638 g (the standard used for gold in Pakistan and India); 1 lb = 453.59237 g exactly. Wheat and other crop prices in Pakistan are quoted per 40 kg maund; the old maund of 40 seer is 37.32 kg.');
    }
  };
  return { meta, spec, UNITS, show, poundsOunces, tolaMashaRatti };
});
