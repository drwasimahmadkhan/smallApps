(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'budget-planner-50-30-20', name: 'Budget Planner 50/30/20', tagline: 'Split monthly income into needs, wants and savings',
    features: ['Classic 50/30/20 or your own split', 'Compare your actual spending to the plan'] };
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
      const inc = L.num(v.income, 'Income', { positive: true, max: 1e13 });
      const s = split(inc, L.num(v.needs, 'Needs %', { min: 0 }), L.num(v.wants, 'Wants %', { min: 0 }), L.num(v.savings, 'Savings %', { min: 0 }));
      const items = [
        { label: 'Needs (rent, bills, groceries, transport)', value: L.fmt(s.needs, 0) },
        { label: 'Wants (eating out, shopping, fun)', value: L.fmt(s.wants, 0) },
        { label: 'Savings and debt repayment', value: L.fmt(s.savings, 0) }
      ];
      const opt = (x, label) => (x === undefined || x === null || String(x).trim() === '') ? null : L.num(x, label, { min: 0 });
      const an = opt(v.actualNeeds, 'Actual needs spending'), aw = opt(v.actualWants, 'Actual wants spending');
      if (an !== null) items.push({ label: 'Needs vs plan', value: (an > s.needs ? 'Over by ' : 'Under by ') + L.fmt(Math.abs(an - s.needs), 0) });
      if (aw !== null) items.push({ label: 'Wants vs plan', value: (aw > s.wants ? 'Over by ' : 'Under by ') + L.fmt(Math.abs(aw - s.wants), 0) });
      if (an !== null && aw !== null) {
        const left = inc - an - aw;
        items.push(left >= 0 ? { label: 'Left to save', value: L.fmt(left, 0) + ' (' + L.pct(left / inc * 100, 1) + ' of income)' }
          : { label: 'Overspent by', value: L.fmt(-left, 0) });
      }
      return { items, highlightFirst: false, bars: [{ label: 'Needs', value: s.needs }, { label: 'Wants', value: s.wants }, { label: 'Savings', value: s.savings }] };
    }
  };
  return { meta, spec, split };
});
