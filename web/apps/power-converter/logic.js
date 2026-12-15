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
  const spec = L.unitConverterSpec(UNITS, { value: '1.5', from: 'ton' });
  return { meta, spec, UNITS };
});
