(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'energy-converter', name: 'Energy Converter', tagline: 'Joules, calories, kWh and BTU', features: ['Electricity units (kWh) and food calories', 'BTU for air conditioners', 'All units at once'] };
  const UNITS = [
    { id: 'j', label: 'Joules', factor: 1 }, { id: 'kj', label: 'Kilojoules', factor: 1000 }, { id: 'cal', label: 'Calories (small)', factor: 4.184 },
    { id: 'kcal', label: 'Kilocalories (food Calories)', factor: 4184 }, { id: 'wh', label: 'Watt-hours', factor: 3600 },
    { id: 'kwh', label: 'Kilowatt-hours (units)', factor: 3.6e6 }, { id: 'btu', label: 'BTU', factor: 1055.05585262 },
    { id: 'ev', label: 'Electronvolts', factor: 1.602176634e-19 }];
  const spec = L.unitConverterSpec(UNITS, { value: '1', from: 'kwh' });
  return { meta, spec, UNITS };
});
