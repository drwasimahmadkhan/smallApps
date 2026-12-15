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
  const spec = L.unitConverterSpec(UNITS, { value: '32', from: 'psi' });
  return { meta, spec, UNITS };
});
