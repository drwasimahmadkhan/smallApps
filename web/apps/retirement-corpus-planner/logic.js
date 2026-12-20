(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'retirement-corpus-planner',
    name: 'Retirement Corpus Planner',
    tagline: 'How much you need to retire and the monthly saving to get there',
    features: ['Corpus needed to cover inflation-adjusted expenses until your chosen age', 'Monthly saving needed, after counting what you have already saved', 'Optional yearly step-up of the saving',
      'Separate returns before and after retirement', 'Year-by-year projection that runs down to zero at the end']
  };

  /** Monthly equivalent of an annual effective rate given in %. */
  function monthly(annualPct) { return Math.pow(1 + annualPct / 100, 1 / 12) - 1; }

  /**
   * Plan a retirement. Expenses are in today's money and rise with inflation
   * every month. Savings are added at the end of each month until retirement;
   * in retirement the month's expense is withdrawn at the start of each month.
   */
  function plan(p) {
    const n = p.retireAge - p.age, m = p.lifeAge - p.retireAge;
    const inf = monthly(p.inflation), jPre = monthly(p.preReturn), jPost = monthly(p.postReturn);
    const expenseAtRetire = p.expense * Math.pow(1 + p.inflation / 100, n);
    const N = m * 12;
    const q = (1 + inf) / (1 + jPost);
    const corpus = Math.abs(1 - q) < 1e-12 ? expenseAtRetire * N : expenseAtRetire * (1 - Math.pow(q, N)) / (1 - q);
    const savingsFV = p.savings * Math.pow(1 + p.preReturn / 100, n);
    const gap = Math.max(0, corpus - savingsFV);
    // One year of end-of-month deposits of 1 grows to F12 by the year end;
    // the monthly amount rises by stepUp % at the start of every year.
    const F12 = jPre === 0 ? 12 : (Math.pow(1 + jPre, 12) - 1) / jPre;
    const g = (p.stepUp || 0) / 100;
    let factor = 0;
    for (let y = 0; y < n; y++) factor += Math.pow(1 + g, y) * F12 * Math.pow(1 + p.preReturn / 100, n - y - 1);
    const monthlySaving = gap / factor;
    // Year-by-year projection (month by month inside).
    const rows = [];
    let bal = p.savings, totalSaved = 0;
    for (let y = 0; y < n; y++) {
      const dep = monthlySaving * Math.pow(1 + g, y);
      for (let k = 0; k < 12; k++) bal = bal * (1 + jPre) + dep;
      totalSaved += dep * 12;
      rows.push({ age: p.age + y + 1, phase: 'Saving', flow: dep * 12, balance: bal });
    }
    let exp = expenseAtRetire;
    for (let y = 0; y < m; y++) {
      let out = 0;
      for (let k = 0; k < 12; k++) { bal = (bal - exp) * (1 + jPost); out += exp; exp *= 1 + inf; }
      rows.push({ age: p.retireAge + y + 1, phase: 'Retired', flow: -out, balance: Math.abs(bal) < 0.005 ? 0 : bal });
    }
    return { years: n, retiredYears: m, expenseAtRetire, corpus, savingsFV, gap, monthlySaving, totalSaved, rows };
  }

  const spec = {
    inputs: [
      { id: 'age', label: 'Your age now', type: 'number', value: '30' },
      { id: 'retireAge', label: 'Retire at age', type: 'number', value: '60' },
      { id: 'lifeAge', label: 'Plan for money to last until age', type: 'number', value: '85' },
      { id: 'expense', label: 'Monthly expenses today (Rs)', type: 'number', value: '100,000', help: 'What you would spend a month in retirement, in today\'s rupees.' },
      { id: 'inflation', label: 'Inflation per year (%)', type: 'number', value: '8', help: 'Example figure. Use your own long-term estimate.' },
      { id: 'preReturn', label: 'Return before retirement (% per year)', type: 'number', value: '12' },
      { id: 'postReturn', label: 'Return after retirement (% per year)', type: 'number', value: '9' },
      { id: 'stepUp', label: 'Raise the monthly saving each year by (%)', type: 'number', value: '0', help: 'For example 10 if your saving grows with your salary. 0 keeps it flat.' },
      { id: 'savings', label: 'Already saved for retirement (Rs)', type: 'number', value: '500,000' }
    ],
    compute(v) {
      const age = L.num(v.age, 'Your age', { integer: true, min: 0, max: 100 });
      const retireAge = L.num(v.retireAge, 'Retirement age', { integer: true, min: 1, max: 110 });
      const lifeAge = L.num(v.lifeAge, 'Age money must last until', { integer: true, min: 1, max: 120 });
      if (retireAge <= age) L.fail('Retirement age must be after your age now.');
      if (lifeAge <= retireAge) L.fail('The age your money must last until must be after the retirement age.');
      const expense = L.num(v.expense, 'Monthly expenses', { positive: true, max: 1e10 });
      const inflation = L.num(v.inflation, 'Inflation', { min: 0, max: 50 });
      const preReturn = L.num(v.preReturn, 'Return before retirement', { min: 0, max: 50 });
      const postReturn = L.num(v.postReturn, 'Return after retirement', { min: 0, max: 50 });
      const savings = String(v.savings === undefined ? '' : v.savings).trim() === '' ? 0 : L.num(v.savings, 'Already saved', { min: 0, max: 1e13 });
      const stepUp = String(v.stepUp === undefined ? '' : v.stepUp).trim() === '' ? 0 : L.num(v.stepUp, 'Yearly rise in saving', { min: 0, max: 50 });
      const r = plan({ age, retireAge, lifeAge, expense, inflation, preReturn, postReturn, savings, stepUp });
      const onTrack = r.gap === 0;
      return {
        items: [
          { label: 'Corpus needed at retirement', value: 'Rs ' + L.fmt(r.corpus, 0), highlight: true },
          { label: stepUp ? 'Monthly saving needed in the first year' : 'Monthly saving needed', value: onTrack ? 'Rs 0 (your savings already cover it)' : 'Rs ' + L.fmt(r.monthlySaving, 0) + (stepUp ? `, rising ${L.fmtSmart(stepUp, 2)}% a year` : '') },
          { label: 'Monthly expenses at retirement', value: 'Rs ' + L.fmt(r.expenseAtRetire, 0) + ` (in ${r.years} years)` },
          { label: 'Your current savings will grow to', value: 'Rs ' + L.fmt(r.savingsFV, 0) },
          { label: onTrack ? 'Surplus over what you need' : 'Gap to fill by saving', value: 'Rs ' + L.fmt(onTrack ? r.savingsFV - r.corpus : r.gap, 0) },
          { label: 'Total new saving over the years', value: 'Rs ' + L.fmt(r.totalSaved, 0) },
          { label: 'Years in retirement', value: String(r.retiredYears) }
        ],
        table: { caption: 'Year-by-year projection (balance at the end of each year of age)', columns: ['Age', 'Phase', 'Saved / spent in year', 'Balance'],
          rows: r.rows.map(x => [x.age, x.phase, (x.flow < 0 ? '−' : '') + L.fmt(Math.abs(x.flow), 0), L.fmt(x.balance, 0)]) },
        note: 'Saving is assumed at the end of each month and retirement spending at the start of each month, with expenses rising by inflation every month. Returns, inflation and tax are your assumptions, not forecasts; review the plan every year.'
      };
    }
  };
  return { meta, spec, plan };
});
