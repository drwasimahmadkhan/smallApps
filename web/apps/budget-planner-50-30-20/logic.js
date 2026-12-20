(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'budget-planner-50-30-20', name: 'Budget Planner 50/30/20', tagline: 'Split monthly income into needs, wants and savings',
    features: ['Classic 50/30/20 or your own split', 'Compare your actual needs and wants spending to the plan',
      'Shows what is left to save and whether it meets the savings target'] };
  // L.num also reads 0x/0b forms ("0x32" is 50); only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }
  function versus(actual, plan) {
    if (Math.abs(actual - plan) < 0.5) return 'On plan';
    return (actual > plan ? 'Over by ' : 'Under by ') + L.fmt(Math.abs(actual - plan), 0);
  }
  function split(income, needsPct, wantsPct, savePct) {
    const total = needsPct + wantsPct + savePct;
    if (Math.abs(total - 100) > 1e-9) L.fail(`The three percentages must add up to 100 (now ${L.fmtSmart(total)}).`);
    return { needs: income * needsPct / 100, wants: income * wantsPct / 100, savings: income * savePct / 100 };
  }
  const spec = {
    inputs: [
      { id: 'income', label: 'Monthly take-home income', type: 'number', value: '150,000' },
      { id: 'needs', label: 'Needs %', type: 'number', value: '50' },
      { id: 'wants', label: 'Wants %', type: 'number', value: '30' },
      { id: 'savings', label: 'Savings %', type: 'number', value: '20' },
      { id: 'actualNeeds', label: 'Actual needs spending (optional)', type: 'number', value: '' },
      { id: 'actualWants', label: 'Actual wants spending (optional)', type: 'number', value: '' }
    ],
    compute(v) {
      const inc = num(v.income, 'Income', { positive: true, max: 1e13 });
      const s = split(inc, num(v.needs, 'Needs %', { min: 0, max: 100 }), num(v.wants, 'Wants %', { min: 0, max: 100 }), num(v.savings, 'Savings %', { min: 0, max: 100 }));
      const items = [
        { label: 'Needs (rent, bills, groceries, transport)', value: L.fmt(s.needs, 0) },
        { label: 'Wants (eating out, shopping, fun)', value: L.fmt(s.wants, 0) },
        { label: 'Savings and debt repayment', value: L.fmt(s.savings, 0) }
      ];
      const opt = (x, label) => (x === undefined || x === null || String(x).trim() === '') ? null : num(x, label, { min: 0, max: 1e15 });
      const an = opt(v.actualNeeds, 'Actual needs spending'), aw = opt(v.actualWants, 'Actual wants spending');
      if (an !== null) items.push({ label: 'Needs vs plan', value: versus(an, s.needs) });
      if (aw !== null) items.push({ label: 'Wants vs plan', value: versus(aw, s.wants) });
      if (an !== null && aw !== null) {
        const left = inc - an - aw;
        items.push(left >= 0 ? { label: 'Left to save', value: L.fmt(left, 0) + ' (' + L.pct(left / inc * 100, 1) + ' of income)' }
          : { label: 'Overspent by', value: L.fmt(-left, 0) });
        items.push({ label: 'Savings vs target', value: Math.abs(left - s.savings) < 0.5 ? 'On target' : left > s.savings ? 'Ahead by ' + L.fmt(left - s.savings, 0) : 'Short by ' + L.fmt(s.savings - left, 0) });
      }
      return { items, highlightFirst: false, bars: [{ label: 'Needs', value: s.needs }, { label: 'Wants', value: s.wants }, { label: 'Savings', value: s.savings }] };
    }
  };
  return { meta, spec, split };
});
