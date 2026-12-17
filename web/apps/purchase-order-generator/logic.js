(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'purchase-order-generator', name: 'Purchase Order Generator', tagline: 'POs with supplier and items',
    features: ['Your company, the supplier and where to deliver', 'Items with quantity, unit and agreed rate', 'Sales tax and freight added to the total', 'Required delivery date and payment terms', 'Print, or save as PDF from the print dialog'] };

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
  const nice = d => `${d.getUTCDate()} ${L.MONTHS[d.getUTCMonth()].slice(0, 3)} ${d.getUTCFullYear()}`;

  const TERMS = { advance: 'Full payment in advance', delivery: 'Cash on delivery', net15: 'Within 15 days of invoice', net30: 'Within 30 days of invoice', net60: 'Within 60 days of invoice' };

  function order(v) {
    const buyer = block(v.buyer, 'your company details', 6);
    if (!buyer.length) L.fail('Enter your company name (and address) at the top.');
    const supplier = block(v.supplier, 'the Supplier box', 6);
    if (!supplier.length) L.fail('Enter the supplier name and address.');
    const shipTo = block(v.shipTo, 'the Deliver to box', 6);
    const number = clean(v.number);
    if (!number) L.fail('Enter a PO number, for example PO-001.');
    if (number.length > 30) L.fail('The PO number is too long (over 30 characters).');
    const date = L.parseDate(v.date, 'PO date', { minYear: 2000, maxYear: 2100 });
    const deliver = L.parseDate(v.deliverBy, 'Deliver by', { minYear: 2000, maxYear: 2100 });
    const leadDays = L.daysBetween(date, deliver);
    if (leadDays < 0) L.fail('The delivery date must be on or after the PO date.');
    if (leadDays > 730) L.fail('The delivery date is more than two years after the PO date; check the dates.');
    const terms = L.choice(TERMS, v.terms, 'payment terms');
    const cur = clean(v.currency);
    if (cur.length > 6) L.fail('Keep the currency short, like Rs, PKR or USD.');
    const rows = (v.items || []).filter(r => !(blank(r.item) && blank(r.qty) && blank(r.unit) && blank(r.price)));
    if (!rows.length) L.fail('Add at least one item to order.');
    if (rows.length > 100) L.fail('Use at most 100 items on one PO.');
    const lines = rows.map((r, i) => {
      const item = clean(r.item);
      if (!item) L.fail(`Line ${i + 1}: enter what to order.`);
      if (item.length > 120) L.fail(`Line ${i + 1}: the item name is too long (over 120 characters).`);
      const unit = clean(r.unit) || 'pcs';
      if (unit.length > 10) L.fail(`Line ${i + 1}: keep the unit short, like pcs, kg or box.`);
      const q = milli(r.qty, `line ${i + 1} quantity`);
      const rate = paisa(r.price, `line ${i + 1} rate`, 1e9);
      const amount = Math.round(rate * q / 1000);
      if (amount > 1e13) L.fail(`Line ${i + 1}: the amount is too large.`);
      return { item, unit, q, rate, amount };
    });
    const taxPct = blank(v.tax) ? 0 : L.num(v.tax, 'Sales tax (%)', { min: 0, max: 100 });
    const freight = blank(v.freight) ? 0 : paisa(v.freight, 'Freight', 1e9);
    const subtotal = lines.reduce((a, l) => a + l.amount, 0);
    const tax = Math.round(subtotal * taxPct / 100);
    const notes = block(v.notes, 'the instructions', 8);
    return { buyer, supplier, shipTo: shipTo.length ? shipTo : buyer, number, date, deliver, leadDays, terms, cur, lines, taxPct, subtotal, tax, freight, total: subtotal + tax + freight, notes };
  }

  function render(po) {
    const W = 70, out = [];
    out.push(...po.buyer, '', padL('PURCHASE ORDER', W), padL('PO no: ' + po.number, W), padL('Date: ' + nice(po.date), W), '');
    out.push('Supplier:', ...po.supplier.map(l => '  ' + l), '', 'Deliver to:', ...po.shipTo.map(l => '  ' + l), '');
    out.push('Deliver by: ' + nice(po.deliver), 'Payment: ' + po.terms, '');
    out.push(pad('#', 4) + pad('Item', 26) + padL('Qty', 9) + pad(' Unit', 7) + padL('Rate', 11) + padL('Amount', 13), '-'.repeat(W));
    po.lines.forEach((l, i) => {
      const d = wrap(l.item, 25);
      out.push(pad(String(i + 1), 4) + pad(d[0], 26) + padL(qtyText(l.q), 9) + pad(' ' + l.unit, 7) + padL(L.fmt(l.rate / 100), 11) + padL(L.fmt(l.amount / 100), 13));
      for (const extra of d.slice(1)) out.push('    ' + extra);
    });
    out.push('-'.repeat(W));
    const tot = (label, p) => out.push(padL(label, W - 20) + padL(money(p, po.cur), 20));
    tot('Subtotal', po.subtotal);
    if (po.taxPct) tot(`Sales tax (${L.fmtSmart(po.taxPct, 2)}%)`, po.tax);
    if (po.freight) tot('Freight', po.freight);
    tot('PO TOTAL', po.total);
    out.push('', ...wrap('Amount in words: ' + amountWords(po.total, po.cur), W));
    if (po.notes.length) out.push('', 'Instructions:', ...po.notes.map(t => '- ' + t));
    out.push('', 'Please quote the PO number on your delivery challan and invoice.', '', '',
      pad('______________________', 36) + '______________________', pad('Approved by', 36) + 'Supplier acceptance');
    return out.join('\n');
  }

  const spec = {
    inputs: [
      { id: 'buyer', label: 'Your company (name, address, phone)', type: 'textarea', rows: 3, value: 'Sunrise Textiles (Pvt) Ltd\nPlot 45, Industrial Estate, Faisalabad\nPhone 041-1234567' },
      { id: 'supplier', label: 'Supplier (name and address)', type: 'textarea', rows: 3, value: 'Madina Packaging\nSusan Road, Faisalabad' },
      { id: 'shipTo', label: 'Deliver to (blank = your company address)', type: 'textarea', rows: 2, value: '' },
      { id: 'number', label: 'PO number', type: 'text', value: 'PO-001' },
      { id: 'date', label: 'PO date', type: 'date', value: () => L.todayISO() },
      { id: 'deliverBy', label: 'Deliver by', type: 'date', value: () => L.formatDate(L.addDays(L.parseDate(L.todayISO()), 7)) },
      { id: 'terms', label: 'Payment terms', type: 'select', value: 'net30', options: Object.keys(TERMS).map(k => ({ value: k, label: TERMS[k] })) },
      { id: 'currency', label: 'Currency', type: 'text', value: 'Rs' },
      { id: 'items', label: 'Items to order', type: 'rows', rowName: 'item', wide: true, columns: [
        { id: 'item', label: 'Item', placeholder: 'Carton 18x12x12' }, { id: 'qty', label: 'Qty', type: 'number', value: '1' },
        { id: 'unit', label: 'Unit', placeholder: 'pcs' }, { id: 'price', label: 'Rate', type: 'number' }],
        value: [{ item: 'Carton box 18x12x12 inch, 5 ply', qty: '500', unit: 'pcs', price: '95' }, { item: 'Packing tape 2 inch', qty: '48', unit: 'rolls', price: '180' }] },
      { id: 'tax', label: 'Sales tax / GST (%)', type: 'number', value: '18', help: 'Example rate. Use the rate on the supplier\'s invoice, or 0.' },
      { id: 'freight', label: 'Freight / delivery charges', type: 'number', value: '0' },
      { id: 'notes', label: 'Instructions (one per line)', type: 'textarea', rows: 3, value: 'Deliver between 9 am and 5 pm.' }
    ],
    compute(v) {
      const po = order(v);
      return {
        items: [{ label: 'PO total', value: money(po.total, po.cur), highlight: true },
          { label: 'Subtotal', value: money(po.subtotal, po.cur) },
          { label: 'Sales tax', value: money(po.tax, po.cur) },
          { label: 'Deliver by', value: L.longDate(po.deliver) + ` (${po.leadDays} day${po.leadDays === 1 ? '' : 's'} after the PO)` },
          { label: 'Lines', value: `${po.lines.length} item${po.lines.length === 1 ? '' : 's'}` }],
        text: render(po), filename: 'po-' + po.number.replace(/[^\w-]+/g, '_') + '.txt',
        note: 'Press Print and choose "Save as PDF" to email the PO to the supplier.'
      };
    }
  };
  return { meta, spec, order, render };
});
