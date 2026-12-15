(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'volume-converter', name: 'Volume Converter', tagline: 'Litres, gallons, cups and more', features: ['US and UK (imperial) gallons', 'Kitchen cups and spoons', 'Cubic metres and feet'] };
  const UNITS = [
    { id: 'l', label: 'Litres', factor: 1 }, { id: 'ml', label: 'Millilitres', factor: 0.001 }, { id: 'm3', label: 'Cubic metres', factor: 1000 },
    { id: 'galus', label: 'US gallons', factor: 3.785411784 }, { id: 'galuk', label: 'UK gallons', factor: 4.54609 }, { id: 'ft3', label: 'Cubic feet', factor: 28.316846592 },
    { id: 'cup', label: 'Cups (metric, 250 ml)', factor: 0.25 }, { id: 'tbsp', label: 'Tablespoons (15 ml)', factor: 0.015 }, { id: 'tsp', label: 'Teaspoons (5 ml)', factor: 0.005 },
    { id: 'floz', label: 'US fluid ounces', factor: 0.0295735295625 }];
  const spec = L.unitConverterSpec(UNITS, { value: '1', from: 'l' });
  return { meta, spec, UNITS };
});
