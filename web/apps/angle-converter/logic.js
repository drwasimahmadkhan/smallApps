(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'angle-converter', name: 'Angle Converter', tagline: 'Degrees, radians and gradians', features: ['Degrees, radians, gradians and turns', 'Minutes and seconds of arc', 'Negative angles allowed'] };
  const UNITS = [
    { id: 'deg', label: 'Degrees', factor: 1 }, { id: 'rad', label: 'Radians', factor: 180 / Math.PI }, { id: 'grad', label: 'Gradians', factor: 0.9 },
    { id: 'turn', label: 'Turns', factor: 360 }, { id: 'arcmin', label: 'Minutes of arc', factor: 1 / 60 }, { id: 'arcsec', label: 'Seconds of arc', factor: 1 / 3600 }];
  const spec = L.unitConverterSpec(UNITS, { value: '90', from: 'deg', allowNegative: true });
  return { meta, spec, UNITS };
});
