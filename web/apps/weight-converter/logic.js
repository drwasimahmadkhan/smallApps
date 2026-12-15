(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'weight-converter', name: 'Weight Converter', tagline: 'Kilograms, pounds, tolas and more', features: ['Metric and imperial units', 'Tola, masha, ratti, seer and maund', 'All units at once'] };
  const TOLA = 11.6638038;
  const UNITS = [
    { id: 'kg', label: 'Kilograms', factor: 1000 }, { id: 'g', label: 'Grams', factor: 1 }, { id: 'mg', label: 'Milligrams', factor: 0.001 },
    { id: 'lb', label: 'Pounds', factor: 453.59237 }, { id: 'oz', label: 'Ounces', factor: 28.349523125 }, { id: 't', label: 'Tonnes', factor: 1e6 },
    { id: 'tola', label: 'Tola', factor: TOLA }, { id: 'masha', label: 'Masha (1/12 tola)', factor: TOLA / 12 }, { id: 'ratti', label: 'Ratti (1/8 masha)', factor: TOLA / 96 },
    { id: 'seer', label: 'Seer (80 tola)', factor: TOLA * 80 }, { id: 'maund', label: 'Maund (40 seer)', factor: TOLA * 3200 }, { id: 'ct', label: 'Carats', factor: 0.2 }];
  const spec = L.unitConverterSpec(UNITS, { value: '1', from: 'kg', note: '1 tola = 11.6638 g (the standard used for gold in Pakistan and India).' });
  return { meta, spec, UNITS };
});
