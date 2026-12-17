(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'net-worth-calculator', name: 'Net Worth Calculator', tagline: 'Assets minus liabilities with a simple breakdown chart',
    features: ['List what you own and what you owe', 'Breakdown bars by item, debts drawn in red', 'Each item\'s share of your assets or debts', 'Debt-to-asset ratio', 'Download the list as CSV'] };
  function total(rows) { return L.sum(rows.map(r => L.optionalNum(r.amount, 0))); }
  const spec = {
    inputs: [
      { id: 'assets', label: 'What you own', type: 'rows', rowName: 'asset', columns: [{ id: 'name', label: 'Item' }, { id: 'amount', label: 'Value', type: 'number' }],
        value: [{ name: 'Cash and bank', amount: '450,000' }, { name: 'House / plot', amount: '12,000,000' }, { name: 'Car', amount: '2,800,000' }, { name: 'Gold', amount: '900,000' }] },
      { id: 'debts', label: 'What you owe', type: 'rows', rowName: 'debt', columns: [{ id: 'name', label: 'Loan' }, { id: 'amount', label: 'Balance', type: 'number' }],
        value: [{ name: 'Home loan', amount: '4,500,000' }, { name: 'Credit card', amount: '85,000' }] }
    ],
    compute(v) {
      const a = (v.assets || []).filter(r => String(r.amount || '').trim()), d = (v.debts || []).filter(r => String(r.amount || '').trim());
      if (a.length + d.length > 500) L.fail('Keep the list to 500 items or fewer.');
      [...a, ...d].forEach(r => L.num(r.amount, String(r.name || '').trim() || 'Amount', { min: 0, max: 1e13 }));
      const ta = total(a), td = total(d);
      if (!a.length && !d.length) L.fail('Add at least one asset or debt.');
      if (!ta && !td) L.fail('Every amount is 0: add at least one asset or debt with a value above 0.');
      const nw = ta - td;
      const items = [{ label: 'Net worth', value: L.fmt(nw), highlight: true }, { label: 'Total assets', value: L.fmt(ta) }, { label: 'Total debts', value: L.fmt(td) }];
      if (ta) items.push({ label: 'Debt to assets', value: L.pct(td * 100 / ta, 1) });
      const max = Math.max(...[...a, ...d].map(r => L.optionalNum(r.amount, 0)), 1);
      const name = (r, dflt) => String(r.name || '').trim() || dflt;
      const rows = [...a.map(r => [name(r, 'Asset'), 'Own', L.optionalNum(r.amount, 0)]), ...d.map(r => [name(r, 'Debt'), 'Owe', L.optionalNum(r.amount, 0)])];
      const share = r => { const base = r[1] === 'Own' ? ta : td; return base ? L.pct(r[2] / base * 100, 1) : '—'; };
      return { items,
        bars: rows.map(r => ({ label: `${r[0]} (${r[1].toLowerCase()})`, value: r[1] === 'Owe' ? -r[2] : r[2], max, display: (r[1] === 'Owe' ? '-' : '') + L.fmt(r[2], 0) })),
        table: { columns: ['Item', 'Type', 'Amount', 'Share of its side'], rows: rows.map(r => [r[0], r[1], L.fmt(r[2]), share(r)]) },
        note: 'Use today\'s selling value for property, cars and gold, and the amount still owed (not the original loan) for debts. Share is each item\'s part of your total assets or total debts.' };
    }
  };
  return { meta, spec, total };
});
