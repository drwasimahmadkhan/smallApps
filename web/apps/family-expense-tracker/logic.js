(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'family-expense-tracker', name: 'Family Expense Tracker', tagline: 'Shared household spending log',
    features: ['Log who paid, what for, when and how much', 'Totals per family member and per category', 'Pick one month or see every month side by side', 'Compare a month with your household budget']
  };

  const CATEGORIES = {
    groceries: 'Groceries', bills: 'Bills & utilities', rent: 'Rent', school: 'School & tuition', transport: 'Transport & fuel',
    health: 'Health & medicine', eating: 'Eating out', clothes: 'Clothes', events: 'Gifts & events', other: 'Other'
  };

  function blank(x) { return x === undefined || x === null || String(x).trim() === ''; }

  /** Read and check the log. Returns entries sorted by date. */
  function readLog(rows, members) {
    const names = new Map(members.map(m => [m.toLowerCase(), m]));
    const used = (rows || []).filter(r => ['date', 'paidBy', 'amount', 'note'].some(k => !blank(r[k])));
    if (used.length > 5000) L.fail('Enter at most 5,000 expenses.');
    return used.map((r, i) => {
      const n = i + 1;
      const date = L.parseDate(r.date, `the date on row ${n}`, { minYear: 1900, maxYear: 2200 });
      const who = names.get(String(r.paidBy || '').trim().toLowerCase());
      if (!who) L.fail(`Row ${n}: "${String(r.paidBy || '').trim()}" is not in the family members list.`);
      const cat = L.choice(CATEGORIES, blank(r.category) ? 'other' : String(r.category), `category on row ${n}`);
      const amount = L.num(r.amount, `the amount on row ${n}`, { positive: true, max: 1e10 });
      return { date, iso: L.formatDate(date), who, cat, amount: Math.round(amount * 100), note: String(r.note || '').trim() };
    }).sort((a, b) => a.date - b.date);
  }

  function addTo(map, key, c) { map.set(key, (map.get(key) || 0) + c); }

  const spec = {
    inputs: [
      { id: 'members', label: 'Family members who pay (comma separated)', type: 'text', value: 'Abbu, Ammi, Sara', wide: true },
      { id: 'log', label: 'Expenses', type: 'rows', rowName: 'expense', columns: [
        { id: 'date', label: 'Date (YYYY-MM-DD)', placeholder: '2026-12-01' },
        { id: 'paidBy', label: 'Paid by', placeholder: 'Ammi' },
        { id: 'category', label: 'Category', type: 'select', value: 'groceries', options: Object.keys(CATEGORIES).map(k => ({ value: k, label: CATEGORIES[k] })) },
        { id: 'amount', label: 'Amount (Rs)', type: 'number' },
        { id: 'note', label: 'Note', placeholder: 'Monthly ration' }],
        value: [
          { date: '2026-11-03', paidBy: 'Abbu', category: 'rent', amount: '45000', note: 'House rent' },
          { date: '2026-11-05', paidBy: 'Ammi', category: 'groceries', amount: '22000', note: 'Monthly ration' },
          { date: '2026-11-12', paidBy: 'Abbu', category: 'bills', amount: '9500', note: 'Electricity' },
          { date: '2026-12-02', paidBy: 'Abbu', category: 'rent', amount: '45000', note: 'House rent' },
          { date: '2026-12-04', paidBy: 'Ammi', category: 'groceries', amount: '24000', note: 'Monthly ration' },
          { date: '2026-12-10', paidBy: 'Sara', category: 'school', amount: '8000', note: 'Tuition' },
          { date: '2026-12-14', paidBy: 'Abbu', category: 'bills', amount: '7200', note: 'Gas and electricity' }] },
      { id: 'month', label: 'Month to show (YYYY-MM, blank = every month)', type: 'text', value: '', placeholder: '2026-12' },
      { id: 'budget', label: 'Monthly household budget (Rs, optional)', type: 'number', value: '90000' }
    ],
    compute(v) {
      const members = String(v.members || '').split(',').map(s => s.trim()).filter(Boolean);
      if (!members.length) L.fail('Enter at least one family member.');
      if (members.length > 30) L.fail('Enter at most 30 family members.');
      if (new Set(members.map(m => m.toLowerCase())).size !== members.length) L.fail('Each family member needs a different name.');
      let month = String(v.month || '').trim();
      if (month) {
        const m = /^(\d{4})-(\d{2})$/.exec(month);
        if (!m || +m[2] < 1 || +m[2] > 12) L.fail('Enter the month as YYYY-MM, for example 2026-12, or leave it blank.');
      }
      const budget = blank(v.budget) ? null : Math.round(L.num(v.budget, 'the monthly budget', { positive: true, max: 1e10 }) * 100);
      const all = readLog(v.log, members);
      if (!all.length) L.fail('Add at least one expense with a date, who paid and an amount.');
      const shown = month ? all.filter(e => e.iso.slice(0, 7) === month) : all;
      const total = L.sum(shown.map(e => e.amount));
      const byWho = new Map(members.map(m => [m, 0])), byCat = new Map();
      shown.forEach(e => { addTo(byWho, e.who, e.amount); addTo(byCat, e.cat, e.amount); });
      const cats = [...byCat].sort((a, b) => b[1] - a[1]);
      const rs = c => 'Rs ' + L.fmt(c / 100, 2);
      const share = c => total ? ` (${L.fmt(c / total * 100, 1)}%)` : '';
      const items = [
        { label: month ? `Spent in ${month}` : 'Spent in all months', value: rs(total) },
        { label: 'Entries', value: String(shown.length) },
        { label: 'Biggest category', value: cats.length ? `${cats[0][0]}: ${rs(cats[0][1])}${share(cats[0][1])}` : '—' }
      ];
      for (const m of members) items.push({ label: `Paid by ${m}`, value: rs(byWho.get(m)) + share(byWho.get(m)) });
      const months = new Map();
      all.forEach(e => addTo(months, e.iso.slice(0, 7), e.amount));
      let table;
      if (month) {
        if (budget !== null) items.push({ label: total <= budget ? 'Budget left this month' : 'Over budget this month', value: rs(Math.abs(budget - total)) + ` (${L.fmt(total / budget * 100, 1)}% used)` });
        let run = 0;
        table = { caption: `Expenses in ${month}`, columns: ['Date', 'Paid by', 'Category', 'Note', 'Amount', 'Running total'],
          rows: shown.map(e => { run += e.amount; return [e.iso, e.who, e.cat, e.note, L.fmt(e.amount / 100), L.fmt(run / 100)]; }) };
        if (!shown.length) table.rows = [['—', '—', '—', 'No expenses logged in this month yet', '0.00', '0.00']];
      } else {
        items.push({ label: 'Average per month', value: rs(total / months.size) + ` over ${months.size} month${months.size === 1 ? '' : 's'}` });
        table = { caption: 'Spending by month', columns: budget === null ? ['Month', 'Spent', 'Entries'] : ['Month', 'Spent', 'Entries', 'Against budget'],
          rows: [...months].map(([m, c]) => {
            const row = [m, L.fmt(c / 100), String(all.filter(e => e.iso.slice(0, 7) === m).length)];
            if (budget !== null) row.push(c <= budget ? `${L.fmt((budget - c) / 100)} left` : `${L.fmt((c - budget) / 100)} over`);
            return row;
          }) };
      }
      return { items, table, bars: cats.map(([k, c]) => ({ label: k, value: c / 100, display: L.fmt(c / 100, 0) })),
        note: 'Your log is kept only in this browser. Use Download CSV to keep a copy.' };
    }
  };
  return { meta, spec, CATEGORIES };
});
