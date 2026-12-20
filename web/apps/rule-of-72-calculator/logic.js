(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'rule-of-72-calculator', name: 'Rule of 72 Calculator', tagline: 'Years to double money at a given return',
    features: ['Rule of 72, 70 or 69.3 estimate', 'Exact doubling time for yearly, monthly, daily or continuous compounding', 'Return needed to double in a target number of years', 'How long until your money doubles, quadruples and more']
  };

  const NUM_RE = /^[-+]?(\d[\d,]*\.?\d*|\.\d+)$/;
  function dec(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s !== '' && !NUM_RE.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, opts);
  }

  const PERIODS = { yearly: 1, half: 2, quarterly: 4, monthly: 12, daily: 365, continuous: 0 };

  /** Exact years for money to grow by `factor` at ratePct a year, compounded m times a year (0 = continuously). */
  function yearsToGrow(ratePct, m, factor) {
    const r = ratePct / 100;
    return m === 0 ? Math.log(factor) / r : Math.log(factor) / (m * Math.log1p(r / m));
  }

  /** Exact yearly (nominal) rate needed to double in `years`. */
  function rateToDouble(years, m) {
    return m === 0 ? Math.log(2) / years * 100 : m * (Math.pow(2, 1 / (m * years)) - 1) * 100;
  }

  function yearsMonths(y) {
    let whole = Math.floor(y), months = Math.round((y - whole) * 12);
    if (months === 12) { whole++; months = 0; }
    return `about ${whole} year${whole === 1 ? '' : 's'} ${months} month${months === 1 ? '' : 's'}`;
  }

  const spec = {
    inputs: [
      { id: 'rate', label: 'Annual return (%)', type: 'number', value: '12' },
      { id: 'amount', label: 'Amount invested', type: 'number', value: '100,000' },
      { id: 'compounding', label: 'Compounding', type: 'select', value: 'yearly', options: [
        { value: 'yearly', label: 'Yearly' }, { value: 'half', label: 'Half-yearly' }, { value: 'quarterly', label: 'Quarterly' }, { value: 'monthly', label: 'Monthly' }, { value: 'daily', label: 'Daily' }, { value: 'continuous', label: 'Continuous' }] },
      { id: 'rule', label: 'Rule', type: 'select', value: '72', options: [{ value: '72', label: 'Rule of 72 (classic)' }, { value: '70', label: 'Rule of 70' }, { value: '69.3', label: 'Rule of 69.3 (best for continuous)' }] },
      { id: 'target', label: 'I want to double it in (years)', type: 'number', value: '6' }
    ],
    compute(v) {
      const rate = dec(v.rate, 'Annual return', { positive: true, max: 100 });
      const amount = dec(v.amount, 'Amount invested', { min: 0, max: 1e13 });
      if (!Object.prototype.hasOwnProperty.call(PERIODS, v.compounding)) L.fail('Choose how often the return compounds.');
      const m = PERIODS[v.compounding];
      if (!['72', '70', '69.3'].includes(String(v.rule))) L.fail('Choose the rule to use.');
      const K = Number(v.rule);
      const target = dec(v.target, 'Target years', { positive: true, max: 100 });
      const est = K / rate;
      const exact = yearsToGrow(rate, m, 2);
      const err = (est - exact) / exact * 100;
      const needRule = K / target, needExact = rateToDouble(target, m);
      return {
        items: [
          { label: `Rule of ${v.rule} estimate`, value: `${L.fmt(est)} years` },
          { label: 'Exact time to double', value: `${L.fmt(exact)} years (${yearsMonths(exact)})` },
          { label: 'Estimate is off by', value: `${L.fmt(Math.abs(err), 1)}% (${err > 0 ? 'too long' : err < 0 ? 'too short' : 'exact'})` },
          { label: `Return needed to double in ${L.fmtSmart(target, 2)} years`, value: `${L.fmt(needExact)}% exact, ${L.fmt(needRule)}% by the rule` },
          { label: `Grows to after doubling`, value: L.fmt(amount * 2) }
        ],
        table: {
          caption: `${L.fmt(amount)} growing at ${L.fmtSmart(rate, 4)}% a year (${v.compounding === 'continuous' ? 'continuous' : v.compounding} compounding)`,
          columns: ['Growth', 'Exact years', 'Rule estimate', 'Amount'],
          rows: [2, 4, 8, 16, 32].map((f, i) => [`${f}x`, L.fmt(yearsToGrow(rate, m, f)), L.fmt(est * (i + 1)), L.fmt(amount * f)])
        },
        note: 'The rule is a quick mental shortcut and works best for returns between about 6% and 10%. Returns are before tax and inflation; at 10% inflation, money loses half its value in about 7 years.'
      };
    }
  };
  return { meta, spec, yearsToGrow, rateToDouble, yearsMonths };
});
