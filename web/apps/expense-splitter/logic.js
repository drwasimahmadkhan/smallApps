(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'expense-splitter', name: 'Expense Splitter', tagline: "Share group trip costs fairly and see who owes whom",
    features: ['Anyone can pay for anything', 'Split an expense among only some of the group', 'Fewest possible payments to settle up', 'Works in any currency'] };

  /**
   * Net balance per person (paid minus fair share), worked in whole cents so
   * the balances always add up to exactly zero. Each expense may name the
   * people who share it (`among`); otherwise everyone shares it. Leftover
   * cents of an uneven split go to the first sharers in order.
   */
  function balances(people, expenses) {
    const bal = new Map(people.map(p => [p, 0]));
    const paid = new Map(people.map(p => [p, 0]));
    const owed = new Map(people.map(p => [p, 0]));
    let totalC = 0;
    for (const e of expenses) {
      const c = Math.round(e.amount * 100);
      const among = e.among && e.among.length ? e.among : people;
      for (const p of [e.payer, ...among]) if (!bal.has(p)) { bal.set(p, 0); paid.set(p, 0); owed.set(p, 0); }
      paid.set(e.payer, paid.get(e.payer) + c);
      const base = Math.floor(c / among.length);
      let rem = c - base * among.length;
      for (const p of among) { owed.set(p, owed.get(p) + base + (rem > 0 ? 1 : 0)); if (rem > 0) rem--; }
      totalC += c;
    }
    for (const p of bal.keys()) bal.set(p, (paid.get(p) - owed.get(p)) / 100);
    const share = bal.size ? totalC / 100 / bal.size : 0;
    return { bal, total: totalC / 100, share, paid: new Map([...paid].map(([p, c]) => [p, c / 100])), owed: new Map([...owed].map(([p, c]) => [p, c / 100])) };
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
        { id: 'what', label: 'What', placeholder: 'Hotel' }, { id: 'payer', label: 'Paid by', placeholder: 'Name' }, { id: 'amount', label: 'Amount', type: 'number' },
        { id: 'among', label: 'Shared by (blank = everyone)', placeholder: 'e.g. Ali, Sara' }],
        value: [{ what: 'Hotel', payer: 'Ali', amount: '9000' }, { what: 'Food', payer: 'Sara', amount: '3000' }] }
    ],
    compute(v) {
      const people = String(v.people || '').split(',').map(s => s.trim()).filter(Boolean);
      if (people.length < 2) L.fail('Add at least two people.');
      if (new Set(people.map(p => p.toLowerCase())).size !== people.length) L.fail('Each person must have a different name.');
      const norm = new Map(people.map(p => [p.toLowerCase(), p]));
      const expenses = (v.expenses || []).filter(e => String(e.amount === undefined ? '' : e.amount).trim() !== '').map((e, i) => {
        const payer = norm.get(String(e.payer || '').trim().toLowerCase());
        if (!payer) L.fail(`Row ${i + 1}: "${e.payer || ''}" is not in the people list.`);
        const among = String(e.among || '').split(',').map(s => s.trim()).filter(Boolean).map(n => {
          const p = norm.get(n.toLowerCase());
          if (!p) L.fail(`Row ${i + 1}: "${n}" (shared by) is not in the people list.`);
          return p;
        });
        return { payer, among: [...new Set(among)], amount: L.num(e.amount, `Row ${i + 1} amount`, { min: 0, max: 1e12 }) };
      });
      if (!expenses.length) L.fail('Add at least one expense with an amount.');
      const { bal, total, share, paid, owed } = balances(people, expenses);
      const tx = settle(bal);
      const items = [{ label: 'Total spent', value: L.fmt(total) }, { label: 'Average share per person', value: L.fmt(share) }];
      for (const p of people) {
        const b = bal.get(p);
        items.push({ label: p, value: `paid ${L.fmt(paid.get(p))}, share ${L.fmt(owed.get(p))}, ` + (Math.abs(b) < 0.005 ? 'settled' : b > 0 ? 'gets back ' + L.fmt(b) : 'owes ' + L.fmt(-b)) });
      }
      return {
        items,
        table: { caption: 'Who pays whom', columns: ['From', 'To', 'Amount'], rows: tx.length ? tx.map(t => [t.from, t.to, L.fmt(t.amount)]) : [['—', '—', 'Everyone is settled']] }
      };
    }
  };
  return { meta, spec, balances, settle };
});
