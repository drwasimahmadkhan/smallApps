(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'quotation-maker', name: 'Quotation Maker', tagline: 'Price quotes with items, discount and validity',
    features: ['Items with quantity, rate and their own discount %', 'Extra discount on the whole quote and optional sales tax', 'Valid-until date worked out from the validity days', 'Terms such as delivery time and advance payment', 'Total in words, ready to print or save as PDF'] };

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

  /** Works out the quotation in whole paisa. */
  function quote(v) {
    const from = block(v.from, 'your business details', 6);
    if (!from.length) L.fail('Enter your business name (and address) at the top.');
    const to = block(v.to, 'the Quotation for box', 6);
    if (!to.length) L.fail('Enter who the quotation is for.');
    const number = clean(v.number);
    if (!number) L.fail('Enter a quotation number, for example QT-001.');
    if (number.length > 30) L.fail('The quotation number is too long (over 30 characters).');
    const date = L.parseDate(v.date, 'Quotation date', { minYear: 2000, maxYear: 2100 });
    const validDays = L.num(v.validDays, 'Valid for (days)', { integer: true, min: 1, max: 365 });
    const cur = clean(v.currency);
    if (cur.length > 6) L.fail('Keep the currency short, like Rs, PKR or USD.');
    const rows = (v.items || []).filter(r => !(blank(r.desc) && blank(r.qty) && blank(r.price) && blank(r.disc)));
    if (!rows.length) L.fail('Add at least one item.');
    if (rows.length > 100) L.fail('Use at most 100 items on one quotation.');
    const lines = rows.map((r, i) => {
      const desc = clean(r.desc);
      if (!desc) L.fail(`Item ${i + 1}: enter a description.`);
      if (desc.length > 120) L.fail(`Item ${i + 1}: the description is too long (over 120 characters).`);
      const q = milli(r.qty, `item ${i + 1} quantity`);
      const rate = paisa(r.price, `item ${i + 1} rate`, 1e9);
      const discPct = blank(r.disc) ? 0 : L.num(r.disc, `item ${i + 1} discount (%)`, { min: 0, max: 100 });
      const gross = Math.round(rate * q / 1000);
      if (gross > 1e13) L.fail(`Item ${i + 1}: the amount is too large.`);
      const disc = Math.round(gross * discPct / 100);
      return { desc, q, rate, discPct, gross, disc, net: gross - disc };
    });
    const gross = lines.reduce((a, l) => a + l.gross, 0);
    const lineDisc = lines.reduce((a, l) => a + l.disc, 0);
    const afterLines = gross - lineDisc;
    const extra = blank(v.extra) ? 0 : paisa(v.extra, 'Extra discount', 1e11);
    if (extra > afterLines) L.fail('The extra discount is more than the items are worth.');
    const taxPct = blank(v.tax) ? 0 : L.num(v.tax, 'Sales tax (%)', { min: 0, max: 100 });
    const taxable = afterLines - extra;
    const tax = Math.round(taxable * taxPct / 100);
    const terms = block(v.terms, 'the terms', 10);
    return { from, to, number, date, validDays, validUntil: L.addDays(date, validDays), cur, lines, gross, lineDisc, extra, taxPct, taxable, tax, total: taxable + tax, terms };
  }

  function render(qt) {
    const W = 70, out = [];
    out.push(...qt.from, '', padL('QUOTATION', W), padL('Quotation no: ' + qt.number, W), padL('Date: ' + nice(qt.date), W),
      padL('Valid until: ' + nice(qt.validUntil), W), '', 'To:', ...qt.to.map(l => '  ' + l), '');
    out.push(pad('#', 4) + pad('Description', 24) + padL('Qty', 7) + padL('Rate', 11) + padL('Disc', 7) + padL('Amount', 17), '-'.repeat(W));
    qt.lines.forEach((l, i) => {
      const d = wrap(l.desc, 23);
      out.push(pad(String(i + 1), 4) + pad(d[0], 24) + padL(qtyText(l.q), 7) + padL(L.fmt(l.rate / 100), 11) + padL(l.discPct ? L.fmtSmart(l.discPct, 2) + '%' : '-', 7) + padL(L.fmt(l.net / 100), 17));
      for (const extra of d.slice(1)) out.push('    ' + extra);
    });
    out.push('-'.repeat(W));
    const tot = (label, p) => out.push(padL(label, W - 20) + padL(money(p, qt.cur), 20));
    if (qt.lineDisc || qt.extra) { tot('Price before discount', qt.gross); tot('Discount', -(qt.lineDisc + qt.extra)); }
    tot('Amount', qt.taxable);
    if (qt.taxPct) tot(`Sales tax (${L.fmtSmart(qt.taxPct, 2)}%)`, qt.tax);
    tot('TOTAL', qt.total);
    out.push('', ...wrap('Amount in words: ' + amountWords(qt.total, qt.cur), W));
    out.push('', `This quotation is valid for ${qt.validDays} day${qt.validDays === 1 ? '' : 's'}, until ${nice(qt.validUntil)}.`);
    if (qt.terms.length) out.push('', 'Terms:', ...qt.terms.map(t => '- ' + t));
    out.push('', '', '______________________', 'For ' + qt.from[0]);
    return out.join('\n');
  }

  const spec = {
    inputs: [
      { id: 'from', label: 'Your business (name, address, phone)', type: 'textarea', rows: 3, value: 'Hamid Furniture House\nG.T. Road, Gujranwala\nPhone 0321-7654321' },
      { id: 'to', label: 'Quotation for (customer name and address)', type: 'textarea', rows: 3, value: 'City School\nSatellite Town, Gujranwala' },
      { id: 'number', label: 'Quotation number', type: 'text', value: 'QT-001' },
      { id: 'date', label: 'Quotation date', type: 'date', value: () => L.todayISO() },
      { id: 'validDays', label: 'Valid for (days)', type: 'number', value: '15' },
      { id: 'currency', label: 'Currency', type: 'text', value: 'Rs' },
      { id: 'items', label: 'Items', type: 'rows', rowName: 'item', wide: true, columns: [
        { id: 'desc', label: 'Description', placeholder: 'Student chair' }, { id: 'qty', label: 'Qty', type: 'number', value: '1' },
        { id: 'price', label: 'Rate', type: 'number' }, { id: 'disc', label: 'Discount %', type: 'number', placeholder: '0' }],
        value: [{ desc: 'Student chair with writing pad', qty: '40', price: '4,500', disc: '5' }, { desc: 'Teacher table', qty: '2', price: '18,000', disc: '' }] },
      { id: 'extra', label: 'Extra discount on the whole quote (amount)', type: 'number', value: '0' },
      { id: 'tax', label: 'Sales tax / GST (%)', type: 'number', value: '0', help: 'Leave 0 if prices already include tax or you are not registered.' },
      { id: 'terms', label: 'Terms (one per line)', type: 'textarea', rows: 3, value: 'Delivery within 10 days of order.\n50% advance, balance on delivery.' }
    ],
    compute(v) {
      const qt = quote(v);
      return {
        items: [{ label: 'Quoted total', value: money(qt.total, qt.cur), highlight: true },
          { label: 'Price before discount', value: money(qt.gross, qt.cur) },
          { label: 'Total discount', value: money(qt.lineDisc + qt.extra, qt.cur) + (qt.gross ? ` (${L.fmt((qt.lineDisc + qt.extra) / qt.gross * 100, 1)}%)` : '') },
          { label: 'Sales tax', value: money(qt.tax, qt.cur) },
          { label: 'Valid until', value: L.longDate(qt.validUntil) },
          { label: 'In words', value: amountWords(qt.total, qt.cur) }],
        text: render(qt), filename: 'quotation-' + qt.number.replace(/[^\w-]+/g, '_') + '.txt',
        note: 'Press Print and choose "Save as PDF" to send it as a PDF.'
      };
    }
  };
  return { meta, spec, quote, render };
});
