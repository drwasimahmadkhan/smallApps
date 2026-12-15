(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'temperature-converter', name: 'Temperature Converter', tagline: 'Celsius, Fahrenheit and Kelvin', features: ['Celsius, Fahrenheit, Kelvin', 'Rejects values below absolute zero', 'Handy reference points'] };
  const toK = { c: x => x + 273.15, f: x => (x - 32) * 5 / 9 + 273.15, k: x => x };
  function convert(x, from) {
    if (!toK[from]) L.fail('Choose a unit.');
    const k = toK[from](x);
    if (k < -1e-9) L.fail('That is below absolute zero (−273.15 °C).');
    return { c: k - 273.15, f: (k - 273.15) * 9 / 5 + 32, k };
  }
  const spec = {
    inputs: [
      { id: 'value', label: 'Temperature', type: 'number', value: '37' },
      { id: 'from', label: 'From', type: 'select', value: 'c', options: [{ value: 'c', label: 'Celsius (°C)' }, { value: 'f', label: 'Fahrenheit (°F)' }, { value: 'k', label: 'Kelvin (K)' }] }
    ],
    compute(v) {
      const r = convert(L.num(v.value, 'Temperature'), v.from);
      return { items: [{ label: 'Celsius', value: L.fmtSmart(r.c, 2) + ' °C' }, { label: 'Fahrenheit', value: L.fmtSmart(r.f, 2) + ' °F' }, { label: 'Kelvin', value: L.fmtSmart(r.k, 2) + ' K' }],
        highlightFirst: false, note: 'Water freezes at 0 °C (32 °F) and boils at 100 °C (212 °F). Normal body temperature is about 37 °C (98.6 °F).' };
    }
  };
  return { meta, spec, convert };
});
