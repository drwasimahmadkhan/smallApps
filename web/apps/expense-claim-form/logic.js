(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'expense-claim-form', name: 'Expense Claim Form', tagline: 'Staff expense claim with totals',
    features: ['Each expense with date, category, description, amount and whether there is a receipt', 'Totals by category with their share of the claim', 'Takes off any advance: shows what the company pays or what comes back', 'Flags expenses with no receipt and refuses dates after the claim date', 'Printable form with signature lines'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const clean = s => String(s === undefined || s === null ? '' : s).replace(/\s+/g, ' ').trim();
  function block(s, label, maxLines) {
    const out = String(s === undefined || s === null ? '' : s).split(/\r?\n/).map(clean).filter(Boolean);
    if (out.length > maxLines) L.fail(`Use at most ${maxLines} lines for ${label}.`);
    for (const l of out) if (l.length > 90) L.fail(`A line in ${label} is too long (over 90 characters).`);
    return out;
  }
  function paisa(x, label, max) {
    const n = L.num(x, label, { min: 0, max });
    if (Math.abs(n * 100 - Math.round(n * 100)) > 1e-6) L.fail(`${L.sentence(label)} can have at most 2 decimal places.`);
    return Math.round(n * 100);
  }
  const money = (p, cur) => (cur ? cur + ' ' : '') + L.fmt(p / 100);
  const pad = (s, n) => (s.length >= n ? s : s + ' '.repeat(n - s.length));
  const padL = (s, n) => (s.length >= n ? s : ' '.repeat(n - s.length) + s);
  function wrap(s, w) {
    const out = []; let line = '';
    for (const word of s.split(' ')) {
      if (line && line.length + 1 + word.length > w) { out.push(line); line = ''; }
      let wd = word;
      while (wd.length > w) { out.push(wd.slice(0, w)); wd = wd.slice(w); }
      line = line ? line + ' ' + wd : wd;
    }
    out.push(line);
    return out;
  }
  const nice = d => `${d.getUTCDate()} ${L.MONTHS[d.getUTCMonth()].slice(0, 3)} ${d.getUTCFullYear()}`;

  const CATS = { travel: 'Travel and transport', fuel: 'Fuel / mileage', meals: 'Meals and entertainment', lodging: 'Hotel and lodging', office: 'Office supplies', phone: 'Phone and internet', other: 'Other' };
  const YESNO = { yes: 'Yes', no: 'No' };

  function claim(v) {
    const name = clean(v.employee);
    if (!name) L.fail('Enter the employee name.');
    if (name.length > 60) L.fail('The employee name is too long (over 60 characters).');
    const dept = clean(v.dept);
    if (dept.length > 60) L.fail('Keep the department or ID under 60 characters.');
    const purpose = clean(v.purpose);
    if (purpose.length > 150) L.fail('Keep the purpose under 150 characters.');
    const date = L.parseDate(v.date, 'Claim date', { minYear: 2000, maxYear: 2100 });
    const cur = clean(v.currency);
    if (cur.length > 6) L.fail('Keep the currency short, like Rs or PKR.');
    const advance = blank(v.advance) ? 0 : paisa(v.advance, 'Advance received', 1e10);
    const rows = (v.lines || []).filter(r => !['date', 'desc', 'amount'].every(k => blank(r[k])));
    if (!rows.length) L.fail('Add at least one expense.');
    if (rows.length > 200) L.fail('Use at most 200 expense lines.');
    const lines = rows.map((r, i) => {
      const d = L.parseDate(r.date, `the date on line ${i + 1}`, { minYear: 2000, maxYear: 2100 });
      if (d > date) L.fail(`Line ${i + 1}: the expense date is after the claim date.`);
      const cat = L.choice(CATS, r.cat || 'other', `category on line ${i + 1}`);
      const desc = clean(r.desc);
      if (!desc) L.fail(`Line ${i + 1}: describe the expense, for example "Taxi to client office".`);
      if (desc.length > 80) L.fail(`Line ${i + 1}: keep the description under 80 characters.`);
      const amount = paisa(r.amount, `line ${i + 1} amount`, 1e9);
      if (amount === 0) L.fail(`Line ${i + 1}: the amount must be greater than 0.`);
      const receipt = L.choice(YESNO, r.receipt || 'yes', `receipt answer on line ${i + 1}`) === 'Yes';
      return { d, cat, desc, amount, receipt };
    }).sort((a, b) => a.d - b.d);
    const total = lines.reduce((a, l) => a + l.amount, 0);
    return { name, dept, purpose, date, cur, advance, lines, total, balance: total - advance };
  }

  function render(c) {
    const W = 72, out = [];
    out.push('EXPENSE CLAIM', '', 'Employee:   ' + c.name + (c.dept ? '   (' + c.dept + ')' : ''), 'Claim date: ' + nice(c.date));
    if (c.purpose) out.push('Purpose:    ' + c.purpose);
    out.push('', pad('Date', 13) + pad('Category', 24) + pad('Description', 22) + padL('Amount', 13), '-'.repeat(W));
    for (const l of c.lines) {
      const d = wrap(l.desc + (l.receipt ? '' : ' (no receipt)'), 21);
      out.push(pad(nice(l.d), 13) + pad(l.cat, 24) + pad(d[0], 22) + padL(L.fmt(l.amount / 100), 13));
      for (const extra of d.slice(1)) out.push(' '.repeat(37) + extra);
    }
    out.push('-'.repeat(W));
    const tot = (label, p) => out.push(padL(label, W - 20) + padL(money(p, c.cur), 20));
    tot('Total claimed', c.total);
    if (c.advance) { tot('Less advance received', -c.advance); tot(c.balance >= 0 ? 'Payable to employee' : 'To be returned by employee', Math.abs(c.balance)); }
    out.push('', 'I confirm these expenses were spent on company work.', '', '',
      pad('______________________', 25) + pad('______________________', 25) + '______________________', pad('Employee', 25) + pad('Approved by', 25) + 'Accounts');
    return out.join('\n');
  }

  const spec = {
    inputs: [
      { id: 'employee', label: 'Employee name', type: 'text', value: 'Hira Aslam' },
      { id: 'dept', label: 'Department or employee ID', type: 'text', value: 'Sales' },
      { id: 'purpose', label: 'Purpose of the expenses (optional)', type: 'text', value: 'Client visits, December', wide: true },
      { id: 'date', label: 'Claim date', type: 'date', value: () => L.todayISO() },
      { id: 'currency', label: 'Currency', type: 'text', value: 'Rs' },
      { id: 'advance', label: 'Advance already received', type: 'number', value: '0' },
      { id: 'lines', label: 'Expenses', type: 'rows', rowName: 'expense', wide: true, columns: [
        { id: 'date', label: 'Date', type: 'date' },
        { id: 'cat', label: 'Category', type: 'select', value: 'travel', options: Object.keys(CATS).map(k => ({ value: k, label: CATS[k] })) },
        { id: 'desc', label: 'Description', placeholder: 'Taxi to client office' }, { id: 'amount', label: 'Amount', type: 'number' },
        { id: 'receipt', label: 'Receipt?', type: 'select', value: 'yes', options: Object.keys(YESNO).map(k => ({ value: k, label: YESNO[k] })) }],
        value: [{ date: '2026-12-01', cat: 'travel', desc: 'Taxi to client office', amount: '1,250', receipt: 'yes' }, { date: '2026-12-02', cat: 'meals', desc: 'Lunch with client', amount: '3,400', receipt: 'yes' },
          { date: '2026-12-04', cat: 'fuel', desc: 'Petrol for site visit', amount: '4,000', receipt: 'no' }] }
    ],
    compute(v) {
      const c = claim(v);
      const m = p => money(p, c.cur);
      const noReceipt = c.lines.filter(l => !l.receipt);
      const cats = Object.values(CATS).map(cat => { const ls = c.lines.filter(l => l.cat === cat); return [cat, ls.length, ls.reduce((a, l) => a + l.amount, 0)]; }).filter(x => x[1]);
      return {
        items: [{ label: c.balance >= 0 ? 'Payable to employee' : 'Employee returns to company', value: m(Math.abs(c.balance)), highlight: true },
          { label: 'Total claimed', value: m(c.total) + ` (${c.lines.length} expense${c.lines.length === 1 ? '' : 's'})` },
          { label: 'Advance received', value: m(c.advance) },
          { label: 'Without a receipt', value: noReceipt.length ? `${noReceipt.length}, worth ${m(noReceipt.reduce((a, l) => a + l.amount, 0))}` : 'None' }],
        table: { caption: 'By category', columns: ['Category', 'Expenses', 'Amount', 'Share'], rows: cats.map(([cat, n, p]) => [cat, String(n), L.fmt(p / 100), L.pct(p / c.total * 100, 1)]) },
        text: render(c), filename: 'expense-claim-' + c.name.replace(/[^\w-]+/g, '_') + '.txt'
      };
    }
  };
  return { meta, spec, claim, render };
});
