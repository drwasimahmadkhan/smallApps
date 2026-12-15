(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'expense-splitter', name: 'Expense Splitter', tagline: "Share group trip costs fairly and see who owes whom",
    features: ['Anyone can pay for anything', 'Fewest possible payments to settle up', 'Works in any currency'] };

  /** Net balance per person: paid minus fair share. */
  function balances(people, expenses) {
    const bal = new Map(people.map(p => [p, 0]));
    for (const e of expenses) {
      if (!bal.has(e.payer)) bal.set(e.payer, 0);
      bal.set(e.payer, bal.get(e.payer) + e.amount);
    }
    const total = L.sum(expenses.map(e => e.amount));
    const share = bal.size ? total / bal.size : 0;
    for (const [p, b] of bal) bal.set(p, b - share);
    return { bal, total, share };
  }

  /** Greedy settle: largest debtor pays largest creditor. Minimal in practice. */
  function settle(bal) {
    const cents = [...bal].map(([p, b]) => [p, Math.round(b * 100)]);
    const cred = cents.filter(x => x[1] > 0).sort((a, b) => b[1] - a[1]);
    const debt = cents.filter(x => x[1] < 0).map(([p, b]) => [p, -b]).sort((a, b) => b[1] - a[1]);
    const out = [];
    let i = 0, j = 0;
    while (i < debt.length && j < cred.length) {
      const amt = Math.min(debt[i][1], cred[j][1]);
      if (amt > 0) out.push({ from: debt[i][0], to: cred[j][0], amount: amt / 100 });
      debt[i][1] -= amt; cred[j][1] -= amt;
      if (debt[i][1] === 0) i++;
      if (cred[j][1] === 0) j++;
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'people', label: 'People (comma separated)', type: 'text', value: 'Ali, Sara, Bilal', wide: true },
      { id: 'expenses', label: 'Expenses', type: 'rows', rowName: 'expense', columns: [
        { id: 'what', label: 'What', placeholder: 'Hotel' }, { id: 'payer', label: 'Paid by', placeholder: 'Name' }, { id: 'amount', label: 'Amount', type: 'number' }],
        value: [{ what: 'Hotel', payer: 'Ali', amount: '9000' }, { what: 'Food', payer: 'Sara', amount: '3000' }] }
    ],
    compute(v) {
      const people = String(v.people).split(',').map(s => s.trim()).filter(Boolean);
      if (new Set(people.map(p => p.toLowerCase())).size !== people.length) L.fail('Each person must have a different name.');
      const norm = new Map(people.map(p => [p.toLowerCase(), p]));
      const expenses = (v.expenses || []).filter(e => String(e.amount).trim() !== '').map((e, i) => {
        const payer = norm.get(String(e.payer).trim().toLowerCase());
        if (!payer) L.fail(`Row ${i + 1}: "${e.payer}" is not in the people list.`);
        return { payer, amount: L.num(e.amount, `Row ${i + 1} amount`, { min: 0 }) };
      });
      if (people.length < 2) L.fail('Add at least two people.');
      const { bal, total, share } = balances(people, expenses);
      const tx = settle(bal);
      return {
        items: [{ label: 'Total spent', value: L.fmt(total) }, { label: 'Fair share each', value: L.fmt(share) }],
        table: { caption: 'Who pays whom', columns: ['From', 'To', 'Amount'], rows: tx.length ? tx.map(t => [t.from, t.to, L.fmt(t.amount)]) : [['—', '—', 'Everyone is settled']] }
      };
    }
  };
  return { meta, spec, balances, settle };
});
