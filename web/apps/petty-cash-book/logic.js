(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'petty-cash-book', name: 'Petty Cash Book', tagline: 'Track petty cash in and out',
    features: ['Opening balance, then cash in and cash out by date', 'Running balance after every entry', 'Stops you when the box would go below zero', 'Spending by head (tea, postage, stationery...)', 'Top-up needed to bring the box back to its fixed float'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const clean = s => String(s === undefined || s === null ? '' : s).replace(/\s+/g, ' ').trim();
  const TYPES = { out: 'Cash out (paid)', in: 'Cash in (received)' };

  function paisa(x, label) {
    const n = L.num(x, label, { min: 0, max: 1e10 });
    if (Math.abs(n * 100 - Math.round(n * 100)) > 1e-6) L.fail(`${L.sentence(label)} can have at most 2 decimal places.`);
    return Math.round(n * 100);
  }

  /** Entries in date order (same-day entries keep the order typed) with the balance after each. */
  function book(v) {
    const opening = blank(v.opening) ? 0 : paisa(v.opening, 'Opening balance');
    const rows = (v.entries || []).filter(r => !['date', 'voucher', 'desc', 'head', 'amount'].every(k => blank(r[k])));
    if (rows.length > 1000) L.fail('Use at most 1,000 entries.');
    const list = rows.map((r, i) => {
      const date = L.parseDate(r.date, `the date on line ${i + 1}`, { minYear: 2000, maxYear: 2100 });
      L.choice(TYPES, r.type || 'out', `in or out on line ${i + 1}`);
      const desc = clean(r.desc);
      if (!desc) L.fail(`Line ${i + 1}: write what the money was for.`);
      if (desc.length > 80) L.fail(`Line ${i + 1}: keep the description under 80 characters.`);
      const voucher = clean(r.voucher), head = clean(r.head);
      if (voucher.length > 20 || head.length > 30) L.fail(`Line ${i + 1}: keep the voucher under 20 and the head under 30 characters.`);
      const amount = paisa(r.amount, `line ${i + 1} amount`);
      if (!amount) L.fail(`Line ${i + 1}: the amount must be greater than 0.`);
      return { i, date, voucher, desc, head, out: (r.type || 'out') === 'out', amount };
    }).sort((a, b) => a.date - b.date || a.i - b.i);
    let bal = opening;
    for (const e of list) {
      bal += e.out ? -e.amount : e.amount;
      if (bal < 0) L.fail(`On ${L.formatDate(e.date)} ("${e.desc}") the box would be ${L.fmt(-bal / 100)} short. Check the amounts, or enter the cash that came in first.`);
      e.balance = bal;
    }
    const totalIn = list.filter(e => !e.out).reduce((a, e) => a + e.amount, 0);
    const totalOut = list.filter(e => e.out).reduce((a, e) => a + e.amount, 0);
    return { opening, list, totalIn, totalOut, closing: bal };
  }

  const spec = {
    inputs: [
      { id: 'opening', label: 'Opening balance', type: 'number', value: '10,000' },
      { id: 'float', label: 'Fixed float to top back up to (optional)', type: 'number', value: '15,000' },
      { id: 'currency', label: 'Currency', type: 'text', value: 'Rs' },
      { id: 'entries', label: 'Entries', type: 'rows', rowName: 'entry', wide: true, columns: [
        { id: 'date', label: 'Date', type: 'date' }, { id: 'voucher', label: 'Voucher no.' }, { id: 'desc', label: 'Description', placeholder: 'Tea and milk' },
        { id: 'head', label: 'Head (optional)', placeholder: 'Pantry' },
        { id: 'type', label: 'In or out', type: 'select', value: 'out', options: Object.keys(TYPES).map(k => ({ value: k, label: TYPES[k] })) },
        { id: 'amount', label: 'Amount', type: 'number' }],
        value: [
          { date: '2026-12-01', voucher: 'PC-01', desc: 'Tea, milk and sugar', head: 'Pantry', type: 'out', amount: '850' },
          { date: '2026-12-02', voucher: 'PC-02', desc: 'Courier to Karachi office', head: 'Postage', type: 'out', amount: '1,200' },
          { date: '2026-12-03', voucher: '', desc: 'Top-up from main cash', head: '', type: 'in', amount: '5,000' },
          { date: '2026-12-04', voucher: 'PC-03', desc: 'Printer paper and pens', head: 'Stationery', type: 'out', amount: '2,345.50' }] }
    ],
    compute(v) {
      const b = book(v);
      const float = blank(v.float) ? null : paisa(v.float, 'Fixed float');
      const cur = clean(v.currency).slice(0, 6);
      const m = p => (cur ? cur + ' ' : '') + L.fmt(p / 100);
      const heads = new Map();
      for (const e of b.list) if (e.out) heads.set(e.head || 'Other', (heads.get(e.head || 'Other') || 0) + e.amount);
      const top = float === null ? 'No fixed float given' : float >= b.closing ? m(float - b.closing) : `None; the box is ${m(b.closing - float)} over the float`;
      return {
        items: [{ label: 'Cash in the box now', value: m(b.closing), highlight: true },
          { label: 'Total paid out', value: m(b.totalOut) },
          { label: 'Total received', value: m(b.totalIn) },
          { label: 'Top-up needed', value: top },
          { label: 'Spent by head', value: heads.size ? [...heads].sort((x, y) => y[1] - x[1]).map(([h, p]) => `${h} ${L.fmt(p / 100)}`).join('; ') : 'Nothing paid out yet' }],
        table: { caption: 'Petty cash book (in date order)', columns: ['Date', 'Voucher', 'Description', 'In', 'Out', 'Balance'],
          rows: [['', '', 'Opening balance', '', '', L.fmt(b.opening / 100)]].concat(b.list.map(e => [L.formatDate(e.date), e.voucher, e.desc + (e.head ? ` (${e.head})` : ''), e.out ? '' : L.fmt(e.amount / 100), e.out ? L.fmt(e.amount / 100) : '', L.fmt(e.balance / 100)])) },
        note: 'Count the cash in the box: it should match the balance. Keep every voucher and receipt.'
      };
    }
  };
  return { meta, spec, book };
});
