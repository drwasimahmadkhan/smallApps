(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'speed-converter', name: 'Speed Converter', tagline: 'km/h, mph, m/s and knots', features: ['km/h, mph, m/s, knots, ft/s', 'Time to cover 100 km at that speed'] };
  const UNITS = [{ id: 'kmh', label: 'km/h', factor: 1 / 3.6 }, { id: 'mph', label: 'mph', factor: 0.44704 }, { id: 'ms', label: 'm/s', factor: 1 }, { id: 'kn', label: 'Knots', factor: 1852 / 3600 }, { id: 'fts', label: 'ft/s', factor: 0.3048 }];
  const spec = L.unitConverterSpec(UNITS, { value: '100', from: 'kmh' });
  return { meta, spec, UNITS };
});
