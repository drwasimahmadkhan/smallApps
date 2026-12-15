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
  const spec = L.unitConverterSpec(UNITS, { value: '1', from: 'm' });
  return { meta, spec, UNITS };
});
