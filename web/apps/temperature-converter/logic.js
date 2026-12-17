(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'temperature-converter', name: 'Temperature Converter', tagline: 'Celsius, Fahrenheit and Kelvin', features: ['Celsius, Fahrenheit, Kelvin', 'Rejects values below absolute zero', 'Handy reference points'] };
  const toK = { c: x => x + 273.15, f: x => (x - 32) * 5 / 9 + 273.15, k: x => x };
  const SCALE = { c: 1, f: 5 / 9, k: 1 }; // size of one degree in kelvin
  /** Converts a temperature reading; refuses anything below absolute zero. */
  function convert(x, from) {
    const k = L.choice(toK, from, 'unit')(x);
    if (k < -1e-9) L.fail('That is below absolute zero (−273.15 °C).');
    return { c: k - 273.15, f: (k - 273.15) * 9 / 5 + 32, k: Math.max(0, k) };
  }
  /** Converts a temperature change (difference): no offset, negative allowed. */
  function convertChange(x, from) {
    const k = x * L.choice(SCALE, from, 'unit');
    return { c: k, f: k * 9 / 5, k };
  }
  const POINTS = [['Absolute zero', 0], ['Water freezes', 273.15], ['Room temperature', 293.15], ['Body temperature', 310.15], ['Water boils (sea level)', 373.15]];
  const spec = {
    inputs: [
      { id: 'value', label: 'Temperature', type: 'number', value: '37' },
      { id: 'from', label: 'From', type: 'select', value: 'c', options: [{ value: 'c', label: 'Celsius (°C)' }, { value: 'f', label: 'Fahrenheit (°F)' }, { value: 'k', label: 'Kelvin (K)' }] },
      { id: 'change', label: 'This is a temperature change, not a reading', type: 'checkbox', value: false },
      { id: 'decimals', label: 'Decimal places', type: 'select', value: '2', options: ['0', '1', '2', '3', '4'].map(d => ({ value: d, label: d })) }
    ],
    compute(v) {
      const x = L.num(v.value, 'Temperature', { min: -1e9, max: 1e9 });
      const d = L.num(v.decimals === undefined ? '2' : v.decimals, 'Decimal places', { min: 0, max: 4, integer: true });
      const isChange = v.change === true || v.change === 'true' || v.change === 'on';
      const r = isChange ? convertChange(x, v.from) : convert(x, v.from);
      const f = n => L.fmtSmart(Math.abs(n) < 0.5 * Math.pow(10, -d) ? 0 : n, d);
      const items = [{ label: 'Celsius', value: f(r.c) + ' °C' }, { label: 'Fahrenheit', value: f(r.f) + ' °F' }, { label: 'Kelvin', value: f(r.k) + ' K' }];
      if (isChange) items.push({ label: 'Rule', value: 'A change of 1 °C (or 1 K) = 1.8 °F' });
      else {
        // Compared to at least 1 decimal place, so 36.6 °C is not called "Same" when showing whole degrees.
        const dd = Math.max(d, 1), diff = L.round(r.c - 37, dd);
        items.push({ label: 'Compared with body temperature (37 °C)', value: diff === 0 ? 'Same' : L.fmtSmart(Math.abs(diff), dd) + ' °C ' + (diff > 0 ? 'warmer' : 'cooler') });
      }
      return { items, highlightFirst: false,
        table: { caption: 'Reference points', columns: ['Point', '°C', '°F', 'K'], rows: POINTS.map(p => [p[0], f(p[1] - 273.15), f((p[1] - 273.15) * 9 / 5 + 32), f(p[1])]) },
        note: isChange ? 'A change has no offset: a rise of 10 °C is a rise of 18 °F, not 50 °F.' : 'Water freezes at 0 °C (32 °F) and boils at 100 °C (212 °F). Normal body temperature is about 37 °C (98.6 °F).' };
    }
  };
  return { meta, spec, convert, convertChange };
});
