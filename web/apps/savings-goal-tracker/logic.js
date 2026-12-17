(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'savings-goal-tracker', name: 'Savings Goal Tracker', tagline: 'Monthly amount needed to reach a goal by a target date',
    features: ['Counts what you already saved', 'Optional profit/return on savings', 'Month-by-month plan'] };
  /** Monthly deposit (end of month) to grow `saved` to `goal` in `months` at annual rate. */
  function needed(goal, saved, months, annualPct) {
    const r = annualPct / 1200;
    const fvSaved = saved * Math.pow(1 + r, months);
    const gap = goal - fvSaved;
    if (gap <= 0) return 0;
    if (r === 0) return gap / months;
    return gap * r / (Math.pow(1 + r, months) - 1);
  }
  function monthsUntil(fromISO, toISO) {
    const a = L.parseDate(fromISO, 'Start date'), b = L.parseDate(toISO, 'Target date');
    if (L.daysBetween(a, b) <= 0) L.fail('Target date must be after today.');
    const d = L.ymdDiff(a, b);
    return Math.max(1, d.years * 12 + d.months + (d.days > 0 ? 1 : 0));
  }
  const spec = {
    inputs: [
      { id: 'goal', label: 'Goal amount', type: 'number', value: '500,000' },
      { id: 'saved', label: 'Already saved', type: 'number', value: '50,000' },
      { id: 'date', label: 'Target date', type: 'date', value: () => L.formatDate(L.addMonths(L.parseDate(L.todayISO()), 24)) },
      { id: 'rate', label: 'Annual return on savings (%)', type: 'number', value: '0' }
    ],
    compute(v) {
      const goal = L.num(v.goal, 'Goal', { positive: true, max: 1e13 });
      const saved = L.num(v.saved || '0', 'Already saved', { min: 0 });
      const rate = L.num(v.rate || '0', 'Return', { min: 0, max: 50 });
      const months = monthsUntil(v.today || L.todayISO(), v.date); // v.today only set by tests
      if (months > 1200) L.fail('Target date must be within 100 years.');
      const pay = needed(goal, saved, months, rate);
      const r = rate / 1200;
      let bal = saved; const rows = [];
      for (let m = 1; m <= months; m++) { bal = bal * (1 + r) + pay; rows.push([m, L.fmt(pay), L.fmt(Math.min(bal, goal * 1.0000001))]); }
      return {
        items: [
          { label: 'Save every month', value: L.fmt(pay) },
          { label: 'Months left', value: String(months) },
          { label: 'Progress so far', value: L.pct(Math.min(100, saved / goal * 100), 1) },
          { label: 'Total you will deposit', value: L.fmt(pay * months) },
          { label: 'Return earned', value: L.fmt(Math.max(0, goal - saved - pay * months)) }
        ],
        table: { caption: 'Plan', columns: ['Month', 'Deposit', 'Balance'], rows },
        note: pay === 0 ? 'You already have enough to reach this goal.' : ''
      };
    }
  };
  return { meta, spec, needed, monthsUntil };
});
