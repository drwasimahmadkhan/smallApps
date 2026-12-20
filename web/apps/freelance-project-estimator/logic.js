(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'freelance-project-estimator',
    name: 'Freelance Project Estimator',
    tagline: 'Estimate project price from tasks and rate',
    features: ['Task list with low and high hour estimates', 'Buffer for revisions and surprises', 'Project expenses passed on to the client', 'Grosses up for platform fees so you keep your price', 'Upfront deposit amount']
  };

  const blank = x => x === undefined || x === null || String(x).trim() === '';

  /** Price for a number of hours, then the quote that leaves that price after the platform fee. */
  function quote(hours, rate, bufferPct, expenses, feePct) {
    const labour = hours * rate;
    const buffer = labour * bufferPct / 100;
    const net = labour + buffer + expenses;
    const gross = net / (1 - feePct / 100);
    return { labour, buffer, net, fee: gross - net, gross };
  }

  const spec = {
    inputs: [
      { id: 'tasks', label: 'Tasks', type: 'rows', rowName: 'task', wide: true, help: 'If you are unsure, give a low and a high estimate. Leave "high" blank when you are sure.',
        columns: [{ id: 'task', label: 'Task' }, { id: 'low', label: 'Hours (low)', type: 'number' }, { id: 'high', label: 'Hours (high)', type: 'number' }],
        value: [{ task: 'Design', low: '8', high: '12' }, { task: 'Build', low: '20', high: '30' }, { task: 'Testing and fixes', low: '5', high: '' }] },
      { id: 'rate', label: 'Hourly rate', type: 'number', value: '3,000' },
      { id: 'buffer', label: 'Buffer for revisions and surprises (%)', type: 'number', value: '15' },
      { id: 'expenses', label: 'Project expenses (fonts, hosting, stock photos)', type: 'number', value: '5,000' },
      { id: 'fee', label: 'Platform fee taken from your payment (%)', type: 'number', value: '10', help: 'For example a freelancing site\'s service fee. Use 0 for direct clients.' },
      { id: 'deposit', label: 'Upfront deposit (%)', type: 'number', value: '50' }
    ],
    compute(v) {
      const tasks = [];
      (v.tasks || []).forEach((r, i) => {
        if (blank(r.task) && blank(r.low) && blank(r.high)) return;
        const name = String(r.task || '').trim() || `Task ${i + 1}`;
        const low = L.num(r.low, `${name} hours`, { min: 0, max: 10000 });
        const high = blank(r.high) ? low : L.num(r.high, `${name} high hours`, { min: 0, max: 10000 });
        if (high < low) L.fail(`${name}: the high estimate (${L.fmtSmart(high)}) is below the low one (${L.fmtSmart(low)}).`);
        tasks.push({ name, low, high });
      });
      if (!tasks.length) L.fail('Add at least one task with hours.');
      const rate = L.num(v.rate, 'Hourly rate', { positive: true, max: 1e9 });
      const bufferPct = blank(v.buffer) ? 0 : L.num(v.buffer, 'Buffer', { min: 0, max: 200 });
      const expenses = blank(v.expenses) ? 0 : L.num(v.expenses, 'Project expenses', { min: 0, max: 1e11 });
      const feePct = blank(v.fee) ? 0 : L.num(v.fee, 'Platform fee', { min: 0, max: 50 });
      const depositPct = blank(v.deposit) ? 0 : L.num(v.deposit, 'Deposit', { min: 0, max: 100 });
      const lowH = L.sum(tasks.map(t => t.low)), highH = L.sum(tasks.map(t => t.high));
      if (lowH + highH === 0) L.fail('The tasks add up to 0 hours.');
      const lo = quote(lowH, rate, bufferPct, expenses, feePct);
      const hi = quote(highH, rate, bufferPct, expenses, feePct);
      const range = lowH === highH;
      const items = [
        { label: range ? 'Price to quote' : 'Price to quote (from the high estimate)', value: L.fmt(hi.gross) },
        { label: 'Hours', value: range ? L.fmtSmart(highH, 2) : `${L.fmtSmart(lowH, 2)} to ${L.fmtSmart(highH, 2)}` },
        { label: 'You keep after the platform fee', value: L.fmt(hi.net) },
        { label: `Platform fee (${L.fmtSmart(feePct)}%)`, value: L.fmt(hi.fee) },
        { label: `Deposit to ask upfront (${L.fmtSmart(depositPct)}%)`, value: L.fmt(hi.gross * depositPct / 100) },
        { label: 'Effective hourly rate you keep', value: L.fmt((hi.net - expenses) / highH) }
      ];
      if (!range) items.splice(1, 0, { label: 'Price range (low to high estimate)', value: `${L.fmt(lo.gross)} to ${L.fmt(hi.gross)}` });
      const rows = tasks.map(t => [t.name, t.low === t.high ? L.fmtSmart(t.low, 2) : `${L.fmtSmart(t.low, 2)}–${L.fmtSmart(t.high, 2)}`, L.fmt(t.high * rate)])
        .concat([
          [`Buffer (${L.fmtSmart(bufferPct)}%)`, '', L.fmt(hi.buffer)],
          ['Expenses', '', L.fmt(expenses)],
          [`Platform fee (${L.fmtSmart(feePct)}%)`, '', L.fmt(hi.fee)],
          ['Quote', L.fmtSmart(highH, 2), L.fmt(hi.gross)]
        ]);
      return {
        items,
        table: { caption: 'Quote breakdown (high estimate)', columns: ['Line', 'Hours', 'Amount'], rows },
        note: 'Quote = (hours × rate + buffer + expenses) ÷ (1 − platform fee), so after the platform takes its cut you still receive your price. Quoting from the high estimate protects you when tasks take longer.'
      };
    }
  };
  return { meta, spec, quote };
});
