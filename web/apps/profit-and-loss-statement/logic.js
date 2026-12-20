(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'profit-and-loss-statement', name: 'Profit and Loss Statement', tagline: 'Simple P&L from income and expenses',
    features: ['Sales, returns, cost of goods sold, running expenses, other income and charges', 'Net sales, gross profit, operating profit and net profit', 'Gross and net margin, with expenses as a share of sales', 'Optional tax on profit; no tax is charged on a loss', 'Statement table to print or download as CSV'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const clean = s => String(s === undefined || s === null ? '' : s).replace(/\s+/g, ' ').trim();
  const TYPES = { revenue: 'Sales / revenue', returns: 'Sales returns and discounts', cogs: 'Cost of goods sold', opex: 'Running expense', otherIncome: 'Other income', otherExpense: 'Other expense (interest, bank charges)' };

  function paisa(x, label) {
    const n = L.num(x, label, { min: 0, max: 1e11 });
    if (Math.abs(n * 100 - Math.round(n * 100)) > 1e-6) L.fail(`${L.sentence(label)} can have at most 2 decimal places.`);
    return Math.round(n * 100);
  }

  /** Builds the statement. Amounts are whole paisa. */
  function statement(v) {
    const rows = (v.lines || []).filter(r => !(blank(r.item) && blank(r.amount)));
    if (!rows.length) L.fail('Add your sales and expenses, one per line.');
    if (rows.length > 200) L.fail('Use at most 200 lines.');
    const groups = Object.fromEntries(Object.keys(TYPES).map(k => [k, []]));
    rows.forEach((r, i) => {
      const typeName = L.choice(TYPES, r.type, `type on line ${i + 1}`);
      const item = clean(r.item) || typeName;
      if (item.length > 60) L.fail(`Line ${i + 1}: keep the name under 60 characters.`);
      groups[r.type].push({ item, amount: paisa(r.amount, `line ${i + 1} amount`) });
    });
    const total = k => groups[k].reduce((a, x) => a + x.amount, 0);
    const revenue = total('revenue'), returns = total('returns');
    if (!revenue) L.fail('Add at least one Sales / revenue line with an amount above 0.');
    if (returns > revenue) L.fail('Sales returns and discounts are more than the sales.');
    const netSales = revenue - returns, cogs = total('cogs'), gross = netSales - cogs;
    const opex = total('opex'), operating = gross - opex;
    const otherIn = total('otherIncome'), otherOut = total('otherExpense');
    const pbt = operating + otherIn - otherOut;
    const taxPct = blank(v.tax) ? 0 : L.num(v.tax, 'Tax on profit (%)', { min: 0, max: 60 });
    const tax = pbt > 0 ? Math.round(pbt * taxPct / 100) : 0;
    return { groups, revenue, returns, netSales, cogs, gross, opex, operating, otherIn, otherOut, pbt, taxPct, tax, net: pbt - tax };
  }

  const margin = (p, s) => L.pct(p / s * 100, 1);

  const spec = {
    inputs: [
      { id: 'business', label: 'Business name', type: 'text', value: 'Rehman General Store' },
      { id: 'period', label: 'Period', type: 'text', value: 'Year ended 30 June 2026' },
      { id: 'currency', label: 'Currency', type: 'text', value: 'Rs' },
      { id: 'lines', label: 'Income and expenses', type: 'rows', rowName: 'line', wide: true, columns: [
        { id: 'item', label: 'Item', placeholder: 'Shop rent' },
        { id: 'type', label: 'Type', type: 'select', value: 'opex', options: Object.keys(TYPES).map(k => ({ value: k, label: TYPES[k] })) },
        { id: 'amount', label: 'Amount', type: 'number' }],
        value: [
          { item: 'Sales', type: 'revenue', amount: '5,000,000' }, { item: 'Returns', type: 'returns', amount: '50,000' },
          { item: 'Stock purchased and sold', type: 'cogs', amount: '3,600,000' }, { item: 'Shop rent', type: 'opex', amount: '480,000' },
          { item: 'Salaries', type: 'opex', amount: '540,000' }, { item: 'Electricity', type: 'opex', amount: '96,000' },
          { item: 'Bank charges', type: 'otherExpense', amount: '6,000' }] },
      { id: 'tax', label: 'Tax on profit (%)', type: 'number', value: '0', help: 'Optional. Use your own rate; income tax slabs change every year, so this is not worked out for you.' }
    ],
    compute(v) {
      const s = statement(v);
      const cur = clean(v.currency).slice(0, 6);
      const m = p => (cur ? cur + ' ' : '') + L.fmt(p / 100);
      const neg = p => (p < 0 ? '(' + L.fmt(-p / 100) + ')' : L.fmt(p / 100));
      const rows = [];
      const add = (label, p, share) => rows.push([label, neg(p), share === false ? '' : margin(p, s.netSales)]);
      for (const x of s.groups.revenue) add('  ' + x.item, x.amount, false);
      for (const x of s.groups.returns) add('  Less: ' + x.item, -x.amount, false);
      add('Net sales', s.netSales);
      for (const x of s.groups.cogs) add('  Less: ' + x.item, -x.amount, false);
      add('Gross profit', s.gross);
      for (const x of s.groups.opex) add('  Less: ' + x.item, -x.amount, false);
      add('Operating profit', s.operating);
      for (const x of s.groups.otherIncome) add('  Add: ' + x.item, x.amount, false);
      for (const x of s.groups.otherExpense) add('  Less: ' + x.item, -x.amount, false);
      add('Profit before tax', s.pbt);
      if (s.taxPct) add(`  Less: tax at ${L.fmtSmart(s.taxPct, 2)}%`, -s.tax, false);
      add(s.net >= 0 ? 'NET PROFIT' : 'NET LOSS', s.net);
      return {
        items: [{ label: s.net >= 0 ? 'Net profit' : 'Net loss', value: m(Math.abs(s.net)) + ` (net margin ${margin(s.net, s.netSales)})`, highlight: true },
          { label: 'Net sales', value: m(s.netSales) },
          { label: 'Gross profit', value: m(s.gross) + ` (gross margin ${margin(s.gross, s.netSales)})` },
          { label: 'Running expenses', value: m(s.opex) + ` (${margin(s.opex, s.netSales)} of sales)` },
          { label: 'Operating profit', value: m(s.operating) },
          { label: 'Tax on profit', value: s.pbt > 0 ? m(s.tax) : 'None (no profit before tax)' }],
        table: { caption: `${clean(v.business) || 'Profit and loss'}: ${clean(v.period) || 'statement'}. Brackets mean minus.`, columns: ['Line', 'Amount', '% of net sales'], rows },
        bars: [{ label: 'Net sales', value: s.netSales / 100, display: L.fmt(s.netSales / 100) }, { label: 'Cost of goods sold', value: s.cogs / 100, display: L.fmt(s.cogs / 100) },
          { label: 'Running expenses', value: s.opex / 100, display: L.fmt(s.opex / 100) }, { label: s.net >= 0 ? 'Net profit' : 'Net loss', value: s.net / 100, display: neg(s.net) }]
      };
    }
  };
  return { meta, spec, statement };
});
