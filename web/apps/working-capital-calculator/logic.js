(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'working-capital-calculator',
    name: 'Working Capital Calculator',
    tagline: 'Current ratio and working capital',
    features: ['Working capital from current assets and liabilities', 'Current, quick and cash ratios', 'Plain-language reading of the ratios', 'Optional days of payables, receivables and stock from yearly sales']
  };

  const blank = x => x === undefined || x === null || String(x).trim() === '';

  function ratios(a, l) {
    const assets = a.cash + a.receivables + a.inventory + a.other;
    const liabilities = l.payables + l.shortDebt + l.other;
    const div = n => (liabilities > 0 ? n / liabilities : null);
    return { assets, liabilities, wc: assets - liabilities, current: div(assets), quick: div(a.cash + a.receivables), cash: div(a.cash) };
  }

  function reading(cr) {
    if (cr === null) return 'No current liabilities: nothing is due within a year.';
    if (cr < 1) return 'Below 1: bills due within a year are more than the assets you can turn into cash. Cash may run short.';
    if (cr < 1.5) return 'Between 1 and 1.5: you can cover short-term bills, but with little room to spare.';
    if (cr <= 3) return 'Between 1.5 and 3: a comfortable range for most small businesses.';
    return 'Above 3: very safe, but money may be sitting idle in stock, cash or unpaid invoices.';
  }

  const ratioText = n => (n === null ? '—' : L.fmt(n, 2));

  const spec = {
    inputs: [
      { id: 'cash', label: 'Cash and bank balance', type: 'number', value: '200,000' },
      { id: 'receivables', label: 'Money customers owe you (receivables)', type: 'number', value: '300,000' },
      { id: 'inventory', label: 'Stock / inventory (at cost)', type: 'number', value: '500,000' },
      { id: 'otherA', label: 'Other current assets (prepaid, advances)', type: 'number', value: '0' },
      { id: 'payables', label: 'Money you owe suppliers (payables)', type: 'number', value: '400,000' },
      { id: 'shortDebt', label: 'Loans and running finance due within a year', type: 'number', value: '100,000' },
      { id: 'otherL', label: 'Other current liabilities (tax, wages due)', type: 'number', value: '0' },
      { id: 'sales', label: 'Yearly sales (optional, for days)', type: 'number', value: '3,650,000' },
      { id: 'cogs', label: 'Yearly cost of goods sold (optional, for days)', type: 'number', value: '2,920,000' }
    ],
    compute(v) {
      const m = (x, label) => L.num(x, label, { min: 0, max: 1e13 });
      const o = (x, label) => (blank(x) ? 0 : m(x, label));
      const a = { cash: m(v.cash, 'Cash'), receivables: m(v.receivables, 'Receivables'), inventory: m(v.inventory, 'Inventory'), other: o(v.otherA, 'Other current assets') };
      const l = { payables: m(v.payables, 'Payables'), shortDebt: o(v.shortDebt, 'Short-term loans'), other: o(v.otherL, 'Other current liabilities') };
      const sales = o(v.sales, 'Yearly sales'), cogs = o(v.cogs, 'Yearly cost of goods sold');
      const r = ratios(a, l);
      if (r.assets === 0 && r.liabilities === 0) L.fail('Enter at least one current asset or liability.');
      const items = [
        { label: r.wc >= 0 ? 'Working capital' : 'Working capital shortfall', value: L.fmt(Math.abs(r.wc)) },
        { label: 'Current ratio', value: ratioText(r.current) },
        { label: 'Quick ratio (without stock)', value: ratioText(r.quick) },
        { label: 'Cash ratio', value: ratioText(r.cash) },
        { label: 'Current assets', value: L.fmt(r.assets) },
        { label: 'Current liabilities', value: L.fmt(r.liabilities) }
      ];
      const rows = [];
      if (sales > 0) rows.push(['Days to collect from customers', L.fmt(a.receivables / sales * 365, 1), 'receivables ÷ sales × 365']);
      if (cogs > 0) {
        rows.push(['Days stock is held', L.fmt(a.inventory / cogs * 365, 1), 'inventory ÷ cost of goods × 365']);
        rows.push(['Days to pay suppliers', L.fmt(l.payables / cogs * 365, 1), 'payables ÷ cost of goods × 365']);
      }
      if (sales > 0 && cogs > 0) rows.push(['Cash conversion cycle', L.fmt(a.receivables / sales * 365 + a.inventory / cogs * 365 - l.payables / cogs * 365, 1), 'collect + stock − pay']);
      return {
        items,
        table: rows.length ? { caption: 'How many days your cash is tied up', columns: ['Measure', 'Days', 'Worked out as'], rows } : undefined,
        note: reading(r.current) + ' Quick ratio leaves out stock and prepaid items because they cannot be turned into cash quickly.'
      };
    }
  };
  return { meta, spec, ratios, reading };
});
