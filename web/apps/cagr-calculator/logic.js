(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'cagr-calculator', name: 'CAGR Calculator', tagline: 'Compound annual growth rate between two values',
    features: ['Growth per year from start and end values', 'Period in years or between two dates (whole years counted exactly)', 'Shows total growth and doubling time', 'Handles losses (negative CAGR) with the halving time'] };
  function cagr(start, end, years) {
    if (start <= 0 || end <= 0) L.fail('Start and end values must be above zero.');
    if (years <= 0) L.fail('The period must be longer than zero.');
    const r = Math.pow(end / start, 1 / years) - 1;
    if (!Number.isFinite(r)) L.fail('That growth is too large to show; check the values and the period.');
    return r;
  }
  // Plain decimals with optional thousands or lakh commas (12,50,000 or 1,250,000); L.num alone reads 0x10 or 1e2.
  function num(value, label, opts) {
    const t = String(value === undefined || value === null ? '' : value).trim();
    if (t !== '' && !/^\+?(?:\d{1,3}(?:,\d{2,3})*|\d+)?(?:\.\d*)?$/.test(t.replace(/^-/, ''))) L.fail(`Enter a valid number for ${label} (like 500000 or 5,00,000).`);
    return L.num(t, label, opts);
  }
  /** Years between two dates: whole anniversaries plus the fraction of the next year, so 1 Jan 2021 to 1 Jan 2023 is exactly 2. */
  function yearsBetween(a, b) {
    let y = b.getUTCFullYear() - a.getUTCFullYear();
    while (y > 0 && L.addMonths(a, 12 * y) > b) y--;
    const from = L.addMonths(a, 12 * y), next = L.addMonths(a, 12 * (y + 1));
    return y + L.daysBetween(from, b) / L.daysBetween(from, next);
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
      const s = num(v.start, 'Start value', { positive: true, max: 1e15 }), e = num(v.end, 'End value', { positive: true, max: 1e15 });
      let years, note = '';
      if (String(v.years || '').trim()) {
        years = num(v.years, 'Years', { positive: true, max: 1000 });
        if (String(v.from || '').trim() || String(v.to || '').trim()) note = 'Using the number of years you typed. Clear "Years" to work from the dates instead.';
      } else {
        if (!String(v.from || '').trim() || !String(v.to || '').trim()) L.fail('Enter the number of years, or both dates.');
        const a = L.parseDate(v.from, 'Start date'), b = L.parseDate(v.to, 'End date');
        if (b <= a) L.fail('The end date must be after the start date.');
        years = yearsBetween(a, b);
        if (years > 1000) L.fail('The dates are more than 1,000 years apart.');
      }
      const r = cagr(s, e, years);
      const items = [{ label: 'CAGR', value: L.pct(r * 100), highlight: true }, { label: 'Total growth', value: L.pct((e / s - 1) * 100) }, { label: 'Period', value: L.fmt(years, 2) + ' years' }];
      if (r > 0) items.push({ label: 'Doubles every', value: L.fmt(Math.log(2) / Math.log(1 + r), 1) + ' years' });
      if (r < 0 && r > -1) items.push({ label: 'Halves every', value: L.fmt(Math.log(0.5) / Math.log(1 + r), 1) + ' years' });
      const rows = [];
      for (let y = 1; y <= Math.min(Math.floor(years), 50); y++) rows.push([y, L.fmt(s * Math.pow(1 + r, y))]);
      return { items, note, table: rows.length ? { caption: 'Value at this growth rate', columns: ['Year', 'Value'], rows } : undefined };
    }
  };
  return { meta, spec, cagr };
});
