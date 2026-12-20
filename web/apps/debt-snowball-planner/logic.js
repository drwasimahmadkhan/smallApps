(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'debt-snowball-planner',
    name: 'Debt Snowball Planner',
    tagline: 'Order debts by snowball or avalanche and see the payoff date',
    features: ['Snowball (smallest balance first) or avalanche (highest interest first)', 'Freed-up minimum payments roll into the next debt',
      'Payoff month and interest paid for every debt', 'Compares both methods side by side']
  };

  const MAX_MONTHS = 600;

  /** Order of attack: snowball = smallest balance first, avalanche = highest APR first. */
  function order(debts, method) {
    return debts.map((d, i) => i).sort((a, b) => {
      const x = debts[a], y = debts[b];
      if (method === 'avalanche') return y.apr - x.apr || x.balance - y.balance || a - b;
      return x.balance - y.balance || y.apr - x.apr || a - b;
    });
  }

  /**
   * Month-by-month simulation. Each month: interest is added, every debt gets
   * its minimum (or what is left of it), and the rest of the fixed monthly
   * budget (minimums + extra) goes to the first unpaid debt in the order.
   * Returns null when the debts are not cleared within MAX_MONTHS.
   */
  function simulate(debts, extra, method) {
    const bal = debts.map(d => d.balance);
    const interest = debts.map(() => 0);
    const paidOff = debts.map(() => 0);
    const budget = L.sum(debts.map(d => d.min)) + extra;
    const ord = order(debts, method);
    let month = 0, totalPaid = 0;
    while (bal.some(b => b > 0.005)) {
      if (month >= MAX_MONTHS) return null;
      month++;
      let left = budget;
      for (let i = 0; i < bal.length; i++) {
        if (bal[i] <= 0.005) continue;
        const int = bal[i] * debts[i].apr / 1200;
        bal[i] += int; interest[i] += int;
      }
      for (let i = 0; i < bal.length; i++) {
        if (bal[i] <= 0.005) continue;
        const pay = Math.min(debts[i].min, bal[i], left);
        bal[i] -= pay; left -= pay; totalPaid += pay;
      }
      for (const i of ord) {
        if (left <= 0) break;
        if (bal[i] <= 0.005) continue;
        const pay = Math.min(bal[i], left);
        bal[i] -= pay; left -= pay; totalPaid += pay;
      }
      for (let i = 0; i < bal.length; i++) if (!paidOff[i] && bal[i] <= 0.005) { paidOff[i] = month; bal[i] = 0; }
    }
    return { months: month, interest, totalInterest: L.sum(interest), totalPaid, paidOff, order: ord, budget };
  }

  function monthName(dt) { return L.MONTHS[dt.getUTCMonth()] + ' ' + dt.getUTCFullYear(); }
  function isBlank(x) { return String(x === undefined || x === null ? '' : x).trim() === ''; }

  const spec = {
    inputs: [
      { id: 'debts', label: 'Your debts', type: 'rows', rowName: 'debt', columns: [
        { id: 'name', label: 'Debt', placeholder: 'Credit card' },
        { id: 'balance', label: 'Balance (Rs)', type: 'number' },
        { id: 'apr', label: 'Interest per year (%)', type: 'number' },
        { id: 'min', label: 'Minimum monthly payment (Rs)', type: 'number' }],
        value: [{ name: 'Credit card', balance: '150,000', apr: '36', min: '7,500' }, { name: 'Personal loan', balance: '400,000', apr: '22', min: '15,000' }, { name: 'Phone instalment', balance: '45,000', apr: '0', min: '7,500' }] },
      { id: 'extra', label: 'Extra you can pay each month on top of the minimums (Rs)', type: 'number', value: '10,000' },
      { id: 'method', label: 'Method', type: 'select', value: 'snowball', options: [{ value: 'snowball', label: 'Snowball: smallest balance first' }, { value: 'avalanche', label: 'Avalanche: highest interest first' }] },
      { id: 'start', label: 'First payment month', type: 'date', value: '2027-01-01' }
    ],
    compute(v) {
      const debts = (v.debts || []).filter(d => !isBlank(d.balance)).map((d, i) => {
        const name = String(d.name || '').trim() || `Debt ${i + 1}`;
        return { name, balance: L.num(d.balance, `${name} balance`, { positive: true, max: 1e12 }),
          apr: L.num(isBlank(d.apr) ? '0' : d.apr, `${name} interest rate`, { min: 0, max: 200 }),
          min: L.num(d.min, `${name} minimum payment`, { min: 0, max: 1e12 }) };
      });
      if (!debts.length) L.fail('Add at least one debt with a balance.');
      if (debts.length > 50) L.fail('Enter at most 50 debts.');
      const extra = isBlank(v.extra) ? 0 : L.num(v.extra, 'Extra payment', { min: 0, max: 1e12 });
      if (v.method !== 'snowball' && v.method !== 'avalanche') L.fail('Choose snowball or avalanche.');
      const start = L.parseDate(v.start, 'First payment month');
      const budget = L.sum(debts.map(d => d.min)) + extra;
      if (budget <= 0) L.fail('Enter minimum payments or an extra amount above 0.');
      const firstInterest = L.sum(debts.map(d => d.balance * d.apr / 1200));
      if (budget <= firstInterest) L.fail(`Your monthly payments (${L.fmt(budget, 0)}) do not cover the first month's interest (${L.fmt(firstInterest, 0)}), so the debts would only grow. Pay more each month.`);
      const res = simulate(debts, extra, v.method);
      if (!res) L.fail('At these payments the debts are not cleared within 50 years. Pay more each month.');
      const other = simulate(debts, extra, v.method === 'snowball' ? 'avalanche' : 'snowball');
      const otherName = v.method === 'snowball' ? 'Avalanche' : 'Snowball';
      const end = L.addMonths(start, res.months - 1);
      const items = [
        { label: 'Debt-free by', value: monthName(end), highlight: true },
        { label: 'Months to clear all debts', value: `${res.months} (${Math.floor(res.months / 12)}y ${res.months % 12}m)` },
        { label: 'Total interest', value: 'Rs ' + L.fmt(res.totalInterest, 0) },
        { label: 'Total paid', value: 'Rs ' + L.fmt(res.totalPaid, 0) },
        { label: 'Monthly payment (minimums + extra)', value: 'Rs ' + L.fmt(budget, 0) }
      ];
      if (other) {
        const diff = other.totalInterest - res.totalInterest;
        items.push({ label: `${otherName} instead`, value: `${other.months} months, interest Rs ${L.fmt(other.totalInterest, 0)} (` +
          (Math.abs(diff) < 0.5 ? 'same interest' : diff > 0 ? `Rs ${L.fmt(diff, 0)} more` : `saves Rs ${L.fmt(-diff, 0)}`) + ')' });
      }
      return {
        items,
        table: { caption: 'Payoff order', columns: ['#', 'Debt', 'Balance', 'Interest %', 'Paid off', 'Month', 'Interest paid'],
          rows: res.order.map((i, k) => [k + 1, debts[i].name, L.fmt(debts[i].balance, 0), L.fmtSmart(debts[i].apr, 2), monthName(L.addMonths(start, res.paidOff[i] - 1)), res.paidOff[i], L.fmt(res.interest[i], 0)]) },
        note: 'Interest is charged monthly at the yearly rate ÷ 12. The total monthly payment stays the same, so each cleared debt frees its minimum for the next one. Avalanche usually costs least; snowball gives quicker early wins.'
      };
    }
  };
  return { meta, spec, simulate, order };
});
