(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'trip-expense-log', name: 'Trip Expense Log', tagline: 'Record spending while travelling',
    features: ['Log each expense in the currency you paid in', 'Everything converted to your home currency at your own rates', 'Totals by category and by day, with a running total',
      'Daily average and budget left', 'Kept in this browser between visits; download the log as CSV'] };

  const CATS = { food: 'Food & drinks', transport: 'Transport', stay: 'Stay', tickets: 'Tickets & sightseeing', shopping: 'Shopping', sim: 'SIM / internet', fees: 'Fees & visas', other: 'Other' };
  const blank = x => x === undefined || x === null || String(x).trim() === '';

  /** "AED = 76.5, USD 280" -> Map code -> home units for 1. */
  function parseRates(text, home) {
    const rates = new Map([[home, 1]]);
    for (const part of String(text || '').split(/[;\n]+|,(?=\s*[A-Za-z])/).map(s => s.trim()).filter(Boolean)) {
      const m = /^([A-Za-z]{3})\s*(?:=|:)?\s*(.+)$/.exec(part);
      if (!m) L.fail(`"${part}" is not a rate. Write rates like AED = 76.5, USD = 280.`);
      const code = m[1].toUpperCase();
      if (code === home) L.fail(`${code} is your home currency, so it needs no rate.`);
      if (rates.has(code)) L.fail(`${code} has two rates. Keep one.`);
      rates.set(code, L.num(m[2], `the rate for ${code}`, { positive: true, max: 1e7 }));
    }
    return rates;
  }

  const spec = {
    inputs: [
      { id: 'home', label: 'Home currency', type: 'text', value: 'PKR' },
      { id: 'rates', label: 'Rates: home currency for 1 unit', type: 'text', value: 'AED = 76.5, USD = 280', wide: true },
      { id: 'budget', label: 'Trip budget in home currency (optional)', type: 'number', value: '60000' },
      { id: 'log', label: 'Expenses', type: 'rows', rowName: 'expense', columns: [
        { id: 'date', label: 'Date', type: 'date' }, { id: 'cat', label: 'Category', type: 'select', value: 'food', options: Object.keys(CATS).map(k => ({ value: k, label: CATS[k] })) },
        { id: 'what', label: 'What', placeholder: 'Dinner' }, { id: 'amount', label: 'Amount', type: 'number' }, { id: 'cur', label: 'Currency', placeholder: 'AED' }],
        value: [
          { date: '2027-06-10', cat: 'transport', what: 'Airport taxi', amount: '120', cur: 'AED' }, { date: '2027-06-10', cat: 'food', what: 'Dinner', amount: '85', cur: 'AED' },
          { date: '2027-06-11', cat: 'tickets', what: 'Burj Khalifa', amount: '169', cur: 'AED' }, { date: '2027-06-11', cat: 'sim', what: 'Data SIM', amount: '10', cur: 'USD' },
          { date: '2027-06-12', cat: 'shopping', what: 'Gifts', amount: '15,000', cur: 'PKR' }] }
    ],
    compute(v) {
      const home = String(v.home || '').trim().toUpperCase();
      if (!/^[A-Z]{3}$/.test(home)) L.fail('Enter your home currency as a 3-letter code, like PKR.');
      const rates = parseRates(v.rates, home);
      const budget = blank(v.budget) ? null : L.num(v.budget, 'Trip budget', { min: 0, max: 1e12 });
      const rows = (v.log || []).filter(r => !blank(r.amount) || !blank(r.what));
      if (!rows.length) L.fail('Add at least one expense with an amount.');
      if (rows.length > 2000) L.fail('Use at most 2,000 expenses.');
      const list = rows.map((r, i) => {
        const n = i + 1;
        const date = L.parseDate(r.date, `the date of expense ${n}`, { minYear: 1900, maxYear: 2200 });
        L.choice(CATS, r.cat, `category for expense ${n}`);
        const amount = L.num(r.amount, `the amount of expense ${n}`, { positive: true, max: 1e10 });
        const cur = blank(r.cur) ? home : String(r.cur).trim().toUpperCase();
        if (!rates.has(cur)) L.fail(`Expense ${n} is in ${cur}, which has no rate. Add ${cur} = ... to the rates.`);
        // whole paisa/cents in the home currency, so lines add up exactly
        return { n, date, cat: r.cat, what: String(r.what || '').trim() || CATS[r.cat], amount, cur, cents: Math.round(amount * rates.get(cur) * 100) };
      }).sort((a, b) => a.date - b.date || a.n - b.n);
      const total = L.sum(list.map(e => e.cents));
      const first = list[0].date, last = list[list.length - 1].date;
      const days = L.daysBetween(first, last) + 1;
      const byCat = new Map(), byCur = new Map(), byDay = new Map();
      for (const e of list) {
        byCat.set(e.cat, (byCat.get(e.cat) || 0) + e.cents);
        byCur.set(e.cur, (byCur.get(e.cur) || 0) + e.amount);
        byDay.set(L.formatDate(e.date), (byDay.get(L.formatDate(e.date)) || 0) + e.cents);
      }
      const money = c => `${home} ${L.fmtLakh(c / 100, 2)}`;
      const top = [...byDay].sort((a, b) => b[1] - a[1])[0];
      const items = [
        { label: 'Total spent', value: money(total), highlight: true },
        { label: 'Per day', value: `${money(Math.round(total / days))} over ${days} day${days === 1 ? '' : 's'} (${L.formatDate(first)} to ${L.formatDate(last)})` },
        { label: 'Most spent in a day', value: `${money(top[1])} on ${top[0]}` },
        { label: 'Paid in each currency', value: [...byCur].map(([c, a]) => `${c} ${L.fmt(L.round(a, 2), 2)}`).join(' · ') }
      ];
      if (budget !== null) {
        const left = Math.round(budget * 100) - total;
        items.splice(1, 0, { label: left >= 0 ? 'Budget left' : 'Over budget by', value: money(Math.abs(left)) + (budget > 0 ? ` (${L.pct(total / (budget * 100) * 100, 0)} used)` : '') });
      }
      let run = 0;
      return {
        items,
        bars: [...byCat].sort((a, b) => b[1] - a[1]).map(([k, c]) => ({ label: CATS[k], value: c / 100, display: `${L.fmtLakh(c / 100, 2)} (${L.pct(total ? c / total * 100 : 0, 0)})` })),
        table: { caption: `Expenses by date (in ${home})`, columns: ['Date', 'Category', 'What', 'Paid', home, 'Running total'],
          rows: list.map(e => { run += e.cents; return [L.formatDate(e.date), CATS[e.cat], e.what, `${e.cur} ${L.fmt(e.amount, 2)}`, L.fmtLakh(e.cents / 100, 2), L.fmtLakh(run / 100, 2)]; }) },
        note: 'Your log is kept in this browser only. Use Download CSV for a copy. Rates are the ones you enter (use what your card or money changer actually charged).'
      };
    }
  };
  return { meta, spec, parseRates };
});
