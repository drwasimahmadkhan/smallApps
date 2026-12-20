(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'simple-interest-calculator',
    name: 'Simple Interest Calculator',
    tagline: 'Interest and total for simple-interest loans',
    features: ['Interest = principal × rate × time, with time in years, months or days',
      'Total to repay and the equal monthly instalment of a flat-rate loan',
      'The reducing-balance rate a flat rate really equals', 'Year-by-year table of interest and amount owed']
  };

  // L.num also reads 0x/0b forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }

  /** Simple interest I = P × R/100 × T (T in years). */
  function simple(principal, ratePct, years) {
    const interest = principal * ratePct / 100 * years;
    return { interest, total: principal + interest };
  }

  /**
   * Reducing-balance annual rate (nominal, monthly compounding, as banks quote
   * it) whose EMI equals the flat-rate instalment. Bisection on the monthly rate.
   */
  function flatToReducing(principal, instalment, months) {
    if (instalment * months <= principal + 1e-9) return 0;
    let lo = 0, hi = 1;
    while (L.pmt(hi, months, principal) < instalment && hi < 1e6) hi *= 2;
    for (let i = 0; i < 200; i++) {
      const mid = (lo + hi) / 2;
      if (L.pmt(mid, months, principal) < instalment) lo = mid; else hi = mid;
    }
    return (lo + hi) / 2 * 12 * 100;
  }

  function yearsOf(t, unit, basis) {
    if (unit === 'years') return t;
    if (unit === 'months') return t / 12;
    return t / basis;
  }

  const spec = {
    inputs: [
      { id: 'principal', label: 'Principal (amount borrowed or deposited)', type: 'number', value: '100,000' },
      { id: 'rate', label: 'Interest rate (% per year)', type: 'number', value: '12' },
      { id: 'time', label: 'Time', type: 'number', value: '3' },
      { id: 'unit', label: 'Time is in', type: 'select', value: 'years', options: [{ value: 'years', label: 'Years' }, { value: 'months', label: 'Months' }, { value: 'days', label: 'Days' }] },
      { id: 'basis', label: 'Days in a year (for days only)', type: 'select', value: '365', options: [{ value: '365', label: '365 (actual)' }, { value: '360', label: '360 (banker\'s year)' }] }
    ],
    compute(v) {
      const P = num(v.principal, 'Principal', { positive: true, max: 1e13 });
      const R = num(v.rate, 'Interest rate', { min: 0, max: 100 });
      if (!['years', 'months', 'days'].includes(v.unit)) L.fail('Choose whether time is in years, months or days.');
      const basis = v.basis === '360' ? 360 : 365;
      const caps = { years: 100, months: 1200, days: 36500 };
      const t = num(v.time, 'Time', { positive: true, max: caps[v.unit] });
      const years = yearsOf(t, v.unit, basis);
      const r = simple(P, R, years);
      const items = [
        { label: 'Simple interest', value: L.fmt(r.interest) },
        { label: 'Total amount (principal + interest)', value: L.fmt(r.total) },
        { label: 'Time in years', value: L.fmtSmart(years, 4) },
        { label: 'Interest per year', value: L.fmt(P * R / 100) }
      ];
      const months = v.unit === 'years' ? t * 12 : v.unit === 'months' ? t : null;
      let note = 'Simple interest is charged only on the original principal, never on interest already added.';
      if (months !== null && Number.isInteger(Math.round(months * 1e9) / 1e9) && months >= 1) {
        const n = Math.round(months);
        const inst = r.total / n;
        items.push({ label: `Equal monthly instalment (${n} months)`, value: L.fmt(inst) });
        if (R > 0) {
          const apr = flatToReducing(P, inst, n);
          items.push({ label: 'Equivalent reducing-balance rate', value: L.fmt(apr) + '% a year' });
          note += ` If this is a flat-rate loan repaid in ${n} equal monthly instalments, you pay what a reducing-balance loan at about ${L.fmt(apr, 1)}% would cost, because flat interest is charged on the full amount even after you have repaid part of it.`;
        }
      }
      const rows = [];
      const whole = Math.floor(years + 1e-9);
      for (let y = 1; y <= whole; y++) rows.push([`Year ${y}`, L.fmt(P * R / 100), L.fmt(P * R / 100 * y), L.fmt(P + P * R / 100 * y)]);
      if (years - whole > 1e-9) rows.push([whole ? `Year ${whole + 1} (part)` : 'Whole period', L.fmt(P * R / 100 * (years - whole)), L.fmt(r.interest), L.fmt(r.total)]);
      return {
        items,
        bars: [{ label: 'Principal', value: P, display: L.fmt(P, 0) }, { label: 'Interest', value: r.interest, display: L.fmt(r.interest, 0) }],
        table: { caption: 'Interest year by year', columns: ['Period', 'Interest in period', 'Interest so far', 'Amount owed'], rows },
        note
      };
    }
  };
  return { meta, spec, simple, flatToReducing };
});
