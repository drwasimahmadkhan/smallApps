(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'cagr-calculator', name: 'CAGR Calculator', tagline: 'Compound annual growth rate between two values',
    features: ['Growth per year from start and end values', 'Period in years or between two dates', 'Shows total growth and doubling time', 'Handles losses (negative CAGR)'] };
  function cagr(start, end, years) {
    if (start <= 0 || end <= 0) L.fail('Start and end values must be above zero.');
    if (years <= 0) L.fail('The period must be longer than zero.');
    return Math.pow(end / start, 1 / years) - 1;
  }
  const spec = {
    inputs: [
      { id: 'start', label: 'Start value', type: 'number', value: '500,000' },
      { id: 'end', label: 'End value', type: 'number', value: '1,250,000' },
      { id: 'years', label: 'Years (or leave empty and use dates)', type: 'number', value: '6' },
      { id: 'from', label: 'Start date (optional)', type: 'date', value: '' },
      { id: 'to', label: 'End date (optional)', type: 'date', value: '' }
    ],
    compute(v) {
      const s = L.num(v.start, 'Start value', { positive: true }), e = L.num(v.end, 'End value', { positive: true });
      let years;
      if (String(v.years || '').trim()) years = L.num(v.years, 'Years', { positive: true });
      else {
        const a = L.parseDate(v.from, 'Start date'), b = L.parseDate(v.to, 'End date');
        if (b <= a) L.fail('The end date must be after the start date.');
        years = L.daysBetween(a, b) / 365.2425;
      }
      const r = cagr(s, e, years);
      const items = [{ label: 'CAGR', value: L.pct(r * 100), highlight: true }, { label: 'Total growth', value: L.pct((e / s - 1) * 100) }, { label: 'Period', value: L.fmt(years, 2) + ' years' }];
      if (r > 0) items.push({ label: 'Doubles every', value: L.fmt(Math.log(2) / Math.log(1 + r), 1) + ' years' });
      return { items };
    }
  };
  return { meta, spec, cagr };
});
