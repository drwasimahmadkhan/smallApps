(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'school-fee-planner', name: 'School Fee Planner', tagline: 'Fees per child per term',
    features: ['Monthly, per-term, yearly and one-off charges for each child', 'Sibling or scholarship discount per item', 'Cost per term, per year and what to set aside each month', 'Next year\u2019s fees after an expected rise']
  };

  const OFTEN = { monthly: 'Monthly', term: 'Per term', yearly: 'Yearly', once: 'One-off' };
  function blank(x) { return x === undefined || x === null || String(x).trim() === ''; }
  const rs = n => 'Rs ' + L.fmt(n, 0);

  const spec = {
    inputs: [
      { id: 'fees', label: 'Fees', type: 'rows', rowName: 'fee', columns: [
        { id: 'child', label: 'Child', placeholder: 'Ayesha' },
        { id: 'item', label: 'Fee', placeholder: 'Tuition' },
        { id: 'amount', label: 'Amount (Rs)', type: 'number' },
        { id: 'often', label: 'How often', type: 'select', value: 'monthly', options: Object.keys(OFTEN).map(k => ({ value: k, label: OFTEN[k] })) },
        { id: 'discount', label: 'Discount %', type: 'number', value: '0' }],
        value: [
          { child: 'Ayesha', item: 'Tuition (Class 5)', amount: '12000', often: 'monthly', discount: '0' },
          { child: 'Ayesha', item: 'Annual charges', amount: '18000', often: 'yearly', discount: '0' },
          { child: 'Ayesha', item: 'School van', amount: '6000', often: 'monthly', discount: '0' },
          { child: 'Hamza', item: 'Tuition (Class 2)', amount: '10000', often: 'monthly', discount: '10' },
          { child: 'Hamza', item: 'Annual charges', amount: '15000', often: 'yearly', discount: '0' },
          { child: 'Hamza', item: 'Books and uniform', amount: '14000', often: 'once', discount: '0' }] },
      { id: 'months', label: 'Months of monthly fee charged per year', type: 'number', value: '12', help: 'Most schools charge 12, including summer months.' },
      { id: 'terms', label: 'Terms per year', type: 'select', value: '3', options: [{ value: '2', label: '2 (semesters)' }, { value: '3', label: '3 terms' }, { value: '4', label: '4 (quarters)' }] },
      { id: 'rise', label: 'Expected fee rise next year (%)', type: 'number', value: '10' }
    ],
    compute(v) {
      const months = L.num(blank(v.months) ? '12' : v.months, 'months of fee per year', { min: 1, max: 12, integer: true });
      const terms = L.choice({ 2: 2, 3: 3, 4: 4 }, String(v.terms || '3'), 'number of terms');
      const rise = L.num(blank(v.rise) ? '0' : v.rise, 'the expected fee rise', { min: -50, max: 100 });
      const rows = (v.fees || []).filter(r => ['child', 'item', 'amount'].some(k => !blank(r[k])));
      if (!rows.length) L.fail('Add at least one fee with the child\u2019s name and an amount.');
      if (rows.length > 500) L.fail('Enter at most 500 fee rows.');
      const kids = new Map();
      rows.forEach((r, i) => {
        const n = i + 1, child = String(r.child || '').trim();
        if (!child) L.fail(`Fee row ${n} needs the child\u2019s name.`);
        const item = String(r.item || '').trim() || `Fee ${n}`;
        const amount = L.num(r.amount, `the amount of ${item} for ${child}`, { min: 0, max: 1e8 });
        const often = L.choice(OFTEN, blank(r.often) ? 'monthly' : String(r.often), `payment frequency for ${item}`);
        const disc = L.num(blank(r.discount) ? '0' : r.discount, `the discount on ${item} for ${child}`, { min: 0, max: 100 });
        const net = amount * (1 - disc / 100);
        const key = child.toLowerCase();
        if (!kids.has(key)) kids.set(key, { name: child, month: 0, recurring: 0, once: 0, saved: 0 });
        const k = kids.get(key);
        const times = often === 'Monthly' ? months : often === 'Per term' ? terms : 1;
        if (often === 'Monthly') k.month += net;
        if (often === 'One-off') k.once += net; else k.recurring += net * times;
        k.saved += (amount - net) * times;
      });
      const list = [...kids.values()];
      const recurring = L.sum(list.map(k => k.recurring)), once = L.sum(list.map(k => k.once)), year = recurring + once, saved = L.sum(list.map(k => k.saved));
      const top = list.slice().sort((a, b) => (b.recurring + b.once) - (a.recurring + a.once))[0];
      const items = [
        { label: 'Fees this year', value: rs(year) + (once ? ` (incl. ${rs(once)} one-off)` : '') },
        { label: `Per term (${terms} a year)`, value: rs(recurring / terms) + (once ? ', plus one-off costs' : '') },
        { label: 'Set aside each month', value: rs(year / 12) },
        { label: `Next year at ${L.fmtSmart(rise)}% rise`, value: rs(recurring * (1 + rise / 100)) + ' (repeating fees only)' },
        { label: 'Discounts save you', value: rs(saved) + ' a year' }
      ];
      if (list.length > 1) items.push({ label: 'Costliest child', value: `${top.name}: ${rs(top.recurring + top.once)} a year` });
      return {
        items,
        bars: list.map(k => ({ label: k.name, value: L.round(k.recurring + k.once, 0), display: rs(k.recurring + k.once) })),
        table: { caption: 'Each child, after discounts', columns: ['Child', 'Monthly fees', 'Per term', 'One-off', 'Per year'],
          rows: list.map(k => [k.name, rs(k.month), rs(k.recurring / terms), rs(k.once), rs(k.recurring + k.once)]).concat(list.length > 1 ? [['All children', rs(L.sum(list.map(k => k.month))), rs(recurring / terms), rs(once), rs(year)]] : []) },
        note: 'Per term spreads yearly charges evenly over the terms. Many schools take annual charges in one go at admission or in the first term, so keep that month\u2019s extra in mind.'
      };
    }
  };
  return { meta, spec };
});
