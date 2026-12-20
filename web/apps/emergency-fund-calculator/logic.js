(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'emergency-fund-calculator', name: 'Emergency Fund Calculator', tagline: 'Months of expenses covered and target fund size',
    features: ['Target fund from essential monthly costs', 'How many months your savings cover now', 'Monthly saving needed to reach the target by a date', 'Suggests 3, 6 or 9+ months by job security'] };
  const MONTHS = { stable: 3, normal: 6, variable: 9 };
  // L.num also reads 0x/0b forms ("0x10" is 16); only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }
  function plan(essential, saved, months, monthsToGoal) {
    const target = essential * months, gap = Math.max(0, target - saved);
    return { target, gap, covered: essential ? saved / essential : Infinity, perMonth: monthsToGoal ? gap / monthsToGoal : null };
  }
  const spec = {
    inputs: [
      { id: 'essential', label: 'Essential monthly costs (rent, food, bills, loan payments)', type: 'number', value: '120,000' },
      { id: 'saved', label: 'Emergency savings you have now', type: 'number', value: '200,000' },
      { id: 'job', label: 'Income type', type: 'select', value: 'normal', options: [{ value: 'stable', label: 'Very stable job, two incomes (3 months)' }, { value: 'normal', label: 'Normal salaried job (6 months)' }, { value: 'variable', label: 'Freelance, business or one income with dependents (9 months)' }] },
      { id: 'months', label: 'Reach the target in (months)', type: 'number', value: '12' }
    ],
    compute(v) {
      const e = num(v.essential, 'Monthly costs', { positive: true, max: 1e13 });
      const saved = String(v.saved === undefined ? '' : v.saved).trim() === '' ? 0 : num(v.saved, 'Emergency savings', { min: 0, max: 1e15 });
      if (!MONTHS[v.job]) L.fail('Choose your income type.');
      const r = plan(e, saved, MONTHS[v.job], num(v.months, 'Months', { integer: true, min: 1, max: 600 }));
      const items = [{ label: 'Target fund', value: L.fmt(r.target) + ' (' + MONTHS[v.job] + ' months)', highlight: true }, { label: 'Your savings cover', value: L.fmt(r.covered, 1) + ' months' }];
      if (r.gap > 0) items.push({ label: 'Still needed', value: L.fmt(r.gap) }, { label: 'Save per month', value: L.fmt(r.perMonth) });
      else items.push({ label: 'Status', value: 'Target reached' });
      items.push({ label: 'Progress', value: L.fmt(Math.min(100, saved * 100 / r.target), 1) + '% of the target' });
      // Two bars on the same money scale: a single bar would always be drawn full width.
      return { items, bars: [{ label: 'Saved now', value: Math.min(saved, r.target), display: L.fmt(saved, 0) }, { label: 'Target', value: r.target, display: L.fmt(r.target, 0) }],
        note: 'Keep it in an account you can reach within a day, separate from everyday spending.' };
    }
  };
  return { meta, spec, plan };
});
