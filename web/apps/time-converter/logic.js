(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'time-converter', name: 'Time Converter', tagline: 'Seconds to years and in between', features: ['Seconds up to years in one view', 'Calendar-average month and year', 'Handy for timeouts and durations'] };
  const UNITS = [
    { id: 'ms', label: 'Milliseconds', factor: 0.001 }, { id: 's', label: 'Seconds', factor: 1 }, { id: 'min', label: 'Minutes', factor: 60 },
    { id: 'h', label: 'Hours', factor: 3600 }, { id: 'd', label: 'Days', factor: 86400 }, { id: 'wk', label: 'Weeks', factor: 604800 },
    { id: 'mo', label: 'Months (average 30.44 days)', factor: 2629746 }, { id: 'yr', label: 'Years (365.2425 days)', factor: 31556952 }];
  const spec = L.unitConverterSpec(UNITS, { value: '1', from: 'h', note: 'Months and years use calendar averages; use Date Difference for exact dates.' });
  return { meta, spec, UNITS };
});
