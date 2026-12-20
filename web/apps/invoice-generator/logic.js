(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'invoice-generator', name: 'Invoice Generator', tagline: 'Professional invoices with tax and print to PDF',
    features: ['Your business and the customer, invoice number, date and due date', 'Any number of items with quantity and rate', 'Discount, sales tax (GST) and delivery charges', 'Total in words (Rupees and Paisa)', 'Print, or save as PDF from the print dialog'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const clean = s => String(s === undefined || s === null ? '' : s).replace(/\s+/g, ' ').trim();

  /** Non-empty trimmed lines of a block of text, with limits. */
  function block(s, label, maxLines) {
    const out = String(s === undefined || s === null ? '' : s).split(/\r?\n/).map(clean).filter(Boolean);
    if (out.length > maxLines) L.fail(`Use at most ${maxLines} lines for ${label}.`);
    for (const l of out) if (l.length > 90) L.fail(`A line in ${label} is too long (over 90 characters).`);
    return out;
  }
  /** A money amount as whole paisa; more than 2 decimal places is refused. */
  function paisa(x, label, max) {
    const n = L.num(x, label, { min: 0, max });
    if (Math.abs(n * 100 - Math.round(n * 100)) > 1e-6) L.fail(`${L.sentence(label)} can have at most 2 decimal places.`);
    return Math.round(n * 100);
  }
  /** A quantity as thousandths; more than 3 decimal places is refused. */
  function milli(x, label) {
    const n = L.num(x, label, { positive: true, max: 1e6 });
    if (Math.abs(n * 1000 - Math.round(n * 1000)) > 1e-6) L.fail(`${L.sentence(label)} can have at most 3 decimal places.`);
    return Math.round(n * 1000);
  }
  const money = (p, cur) => (cur ? cur + ' ' : '') + L.fmt(p / 100);
  const qtyText = m => L.fmtSmart(m / 1000, 3);

  const ONES = ['Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen'];
  const TENS = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety'];
  /** Whole number in words with the Pakistani lakh / crore grouping. */
  function words(n) {
    if (n < 20) return ONES[n];
    if (n < 100) return TENS[Math.floor(n / 10)] + (n % 10 ? ' ' + ONES[n % 10] : '');
    const parts = [];
    const step = (size, name) => { if (n >= size) { parts.push(words(Math.floor(n / size)) + ' ' + name); n %= size; } };
    step(1e7, 'Crore'); step(1e5, 'Lakh'); step(1000, 'Thousand'); step(100, 'Hundred');
    if (n) parts.push(words(n));
    return parts.join(' ');
  }
  /** "Rupees One Thousand and Fifty Paisa Only" for rupees; "USD One Thousand and 50/100 Only" otherwise. */
  function amountWords(p, cur) {
    const whole = Math.floor(p / 100), cents = p % 100;
    if (/^(rs\.?|pkr|₨|rupees?)$/i.test(cur || 'Rs')) return 'Rupees ' + words(whole) + (cents ? ' and ' + words(cents) + ' Paisa' : '') + ' Only';
    return (cur ? cur + ' ' : '') + words(whole) + (cents ? ' and ' + String(cents).padStart(2, '0') + '/100' : '') + ' Only';
  }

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

  /** Works out the invoice. All money is in whole paisa so totals always add up. */
  function invoice(v) {
    const seller = block(v.seller, 'your business details', 6);
    if (!seller.length) L.fail('Enter your business name (and address) at the top.');
    const client = block(v.client, 'the Bill to box', 6);
    if (!client.length) L.fail('Enter who the invoice is for in the Bill to box.');
    const number = clean(v.number);
    if (!number) L.fail('Enter an invoice number, for example INV-001.');
    if (number.length > 30) L.fail('The invoice number is too long (over 30 characters).');
    const date = L.parseDate(v.date, 'Invoice date', { minYear: 2000, maxYear: 2100 });
    const dueDays = blank(v.dueDays) ? 0 : L.num(v.dueDays, 'Payment due in (days)', { integer: true, min: 0, max: 365 });
    const cur = clean(v.currency);
    if (cur.length > 6) L.fail('Keep the currency short, like Rs, PKR or USD.');
    const rows = (v.items || []).filter(r => !(blank(r.desc) && blank(r.qty) && blank(r.price)));
    if (!rows.length) L.fail('Add at least one item.');
    if (rows.length > 100) L.fail('Use at most 100 items on one invoice.');
    const lines = rows.map((r, i) => {
      const desc = clean(r.desc);
      if (!desc) L.fail(`Item ${i + 1}: enter a description.`);
      if (desc.length > 120) L.fail(`Item ${i + 1}: the description is too long (over 120 characters).`);
      const q = milli(r.qty, `item ${i + 1} quantity`);
      const rate = paisa(r.price, `item ${i + 1} rate`, 1e9);
      const amount = Math.round(rate * q / 1000);
      if (amount > 1e13) L.fail(`Item ${i + 1}: the amount is too large.`);
      return { desc, q, rate, amount };
    });
    const discPct = blank(v.discount) ? 0 : L.num(v.discount, 'Discount (%)', { min: 0, max: 100 });
    const taxPct = blank(v.tax) ? 0 : L.num(v.tax, 'Sales tax (%)', { min: 0, max: 100 });
    const delivery = blank(v.delivery) ? 0 : paisa(v.delivery, 'Delivery charges', 1e9);
    const subtotal = lines.reduce((a, l) => a + l.amount, 0);
    const discount = Math.round(subtotal * discPct / 100);
    const taxable = subtotal - discount;
    const tax = Math.round(taxable * taxPct / 100);
    const total = taxable + tax + delivery;
    const notes = block(v.notes, 'the notes', 8);
    return { seller, client, number, date, due: L.addDays(date, dueDays), dueDays, cur, lines, discPct, taxPct, subtotal, discount, taxable, tax, delivery, total, notes };
  }

  const nice = d => `${d.getUTCDate()} ${L.MONTHS[d.getUTCMonth()].slice(0, 3)} ${d.getUTCFullYear()}`;
  const pctText = p => L.fmtSmart(p, 2) + '%';

  function render(inv) {
    const W = 66, out = [];
    out.push(...inv.seller, '', padL('INVOICE', W), padL('Invoice no: ' + inv.number, W), padL('Date: ' + nice(inv.date), W),
      padL('Due date: ' + nice(inv.due) + (inv.dueDays ? '' : ' (on receipt)'), W), '', 'Bill to:', ...inv.client.map(l => '  ' + l), '');
    const head = pad('#', 4) + pad('Description', 28) + padL('Qty', 8) + padL('Rate', 12) + padL('Amount', 14);
    out.push(head, '-'.repeat(W));
    inv.lines.forEach((l, i) => {
      const d = wrap(l.desc, 27);
      out.push(pad(String(i + 1), 4) + pad(d[0], 28) + padL(qtyText(l.q), 8) + padL(L.fmt(l.rate / 100), 12) + padL(L.fmt(l.amount / 100), 14));
      for (const extra of d.slice(1)) out.push('    ' + extra);
    });
    out.push('-'.repeat(W));
    const tot = (label, p) => out.push(padL(label, W - 18) + padL(money(p, inv.cur), 18));
    tot('Subtotal', inv.subtotal);
    if (inv.discount) tot(`Discount (${pctText(inv.discPct)})`, -inv.discount);
    if (inv.taxPct) tot(`Sales tax (${pctText(inv.taxPct)})`, inv.tax);
    if (inv.delivery) tot('Delivery', inv.delivery);
    tot('TOTAL DUE', inv.total);
    out.push('', ...wrap('Amount in words: ' + amountWords(inv.total, inv.cur), W));
    if (inv.notes.length) out.push('', ...inv.notes);
    out.push('', '', padL('______________________', W), padL('Authorised signature', W));
    return out.join('\n');
  }

  const spec = {
    inputs: [
      { id: 'seller', label: 'Your business (name, address, phone, NTN)', type: 'textarea', rows: 4, value: 'Al-Noor Traders\nShop 12, Hall Road, Lahore\nPhone 0300-1234567' },
      { id: 'client', label: 'Bill to (customer name and address)', type: 'textarea', rows: 3, value: 'Bilal Ahmed\nModel Town, Lahore' },
      { id: 'number', label: 'Invoice number', type: 'text', value: 'INV-001' },
      { id: 'date', label: 'Invoice date', type: 'date', value: () => L.todayISO() },
      { id: 'dueDays', label: 'Payment due in (days, 0 = on receipt)', type: 'number', value: '15' },
      { id: 'currency', label: 'Currency', type: 'text', value: 'Rs' },
      { id: 'items', label: 'Items', type: 'rows', rowName: 'item', wide: true, columns: [
        { id: 'desc', label: 'Description', placeholder: 'LED bulb 12W' }, { id: 'qty', label: 'Qty', type: 'number', value: '1' }, { id: 'price', label: 'Rate', type: 'number' }],
        value: [{ desc: 'LED bulb 12W', qty: '20', price: '350' }, { desc: 'Extension board 4-way', qty: '5', price: '1,200' }] },
      { id: 'discount', label: 'Discount (%)', type: 'number', value: '0' },
      { id: 'tax', label: 'Sales tax / GST (%)', type: 'number', value: '18', help: 'Example rate. Use the rate that applies to you, or 0 if you are not registered.' },
      { id: 'delivery', label: 'Delivery charges (not taxed)', type: 'number', value: '0' },
      { id: 'notes', label: 'Notes, bank details or terms', type: 'textarea', rows: 3, value: 'Thank you for your business.' }
    ],
    compute(v) {
      const inv = invoice(v);
      const items = [{ label: 'Total due', value: money(inv.total, inv.cur), highlight: true },
        { label: 'Subtotal', value: money(inv.subtotal, inv.cur) },
        { label: 'Discount', value: money(inv.discount, inv.cur) },
        { label: 'Sales tax', value: money(inv.tax, inv.cur) },
        { label: 'Due date', value: L.longDate(inv.due) },
        { label: 'In words', value: amountWords(inv.total, inv.cur) }];
      return { items, text: render(inv), filename: 'invoice-' + inv.number.replace(/[^\w-]+/g, '_') + '.txt',
        note: 'To save as PDF, press Print and choose "Save as PDF" as the printer. Check the tax rate with your tax adviser.' };
    }
  };
  return { meta, spec, invoice, words, amountWords, render };
});
